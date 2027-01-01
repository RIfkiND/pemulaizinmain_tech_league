"""Zero-hallucination financial arithmetic, Indonesian currency/date parsing,
and AST-validated isolated Python subprocess runner (5-second hard timeout).
"""

from __future__ import annotations

import ast
import asyncio
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

import pandas as pd

TWO_PLACES = Decimal("0.01")
HUNDRED = Decimal("100")

ALLOWED_IMPORTS: frozenset[str] = frozenset(
    {"math", "decimal", "statistics", "pandas", "numpy", "json", "datetime"}
)

BLOCKED_CALLS: frozenset[str] = frozenset(
    {
        "open",
        "eval",
        "exec",
        "compile",
        "__import__",
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
        "dir",
        "breakpoint",
        "input",
        "help",
        "memoryview",
        "type",
        "super",
    }
)

BLOCKED_NAMES: frozenset[str] = frozenset(
    {"__builtins__", "__loader__", "__spec__", "__file__", "__name__", "__package__"}
)

INDONESIAN_MONTHS: dict[str, int] = {
    "jan": 1,
    "januari": 1,
    "feb": 2,
    "februari": 2,
    "mar": 3,
    "maret": 3,
    "apr": 4,
    "april": 4,
    "mei": 5,
    "may": 5,
    "jun": 6,
    "juni": 6,
    "jul": 7,
    "juli": 7,
    "agu": 8,
    "agt": 8,
    "agustus": 8,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "okt": 10,
    "oktober": 10,
    "oct": 10,
    "nov": 11,
    "november": 11,
    "des": 12,
    "desember": 12,
    "dec": 12,
}

_UNIT_MULTIPLIERS: list[tuple[re.Pattern[str], Decimal]] = [
    (re.compile(r"(?<![a-zA-Z])(?:miliar|milyar|bn|b)$", re.IGNORECASE), Decimal("1000000000")),
    (re.compile(r"(?<![a-zA-Z])(?:juta|jt|m)$", re.IGNORECASE), Decimal("1000000")),
    (re.compile(r"(?<![a-zA-Z])(?:ribu|rb|k)$", re.IGNORECASE), Decimal("1000")),
]


class SandboxSecurityError(ValueError):
    """Raised when generated Python code fails static AST safety validation."""


@dataclass(frozen=True, slots=True)
class SandboxResult:
    success: bool
    output: dict[str, Any] = field(default_factory=dict)
    stdout: str = ""
    error: str | None = None
    timed_out: bool = False


def quantize_idr(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def parse_currency_idr(raw: Any) -> Decimal | None:
    """Deterministically parse messy Indonesian & international currency strings into Decimal(2).

    Handles formats such as:
      - "Rp 1.250rb" -> Decimal("1250000.00")
      - "Rp 1,5jt" / "1.5 juta" -> Decimal("1500000.00")
      - "1,250,000.00" -> Decimal("1250000.00")
      - "1.250.000,50" -> Decimal("1250000.50")
      - "Rp. 1.250.000,-" -> Decimal("1250000.00")
      - "1250000" -> Decimal("1250000.00")
      - "500k" / "500rb" -> Decimal("500000.00")
    Returns None for empty, non-numeric, or ambiguous strings (never invents numbers).
    """
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, Decimal):
        return quantize_idr(raw) if raw.is_finite() else None
    if isinstance(raw, (int, float)):
        try:
            d = Decimal(str(raw))
        except InvalidOperation:
            return None
        return quantize_idr(d) if d.is_finite() else None

    text = str(raw).strip()
    if not text:
        return None

    # Strip trailing dash notation like ",-" or ".-"
    text = re.sub(r"[,\.]\-\s*$", "", text).strip()

    # Check leading sign / accounting parentheses
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()
    if text.startswith("-"):
        negative = True
        text = text[1:].strip()
    elif text.startswith("+"):
        text = text[1:].strip()

    # Strip currency prefix/suffix (Rp, Rp., IDR)
    text = re.sub(r"^(?:rp\.?|idr)\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*(?:rp\.?|idr)$", "", text, flags=re.IGNORECASE)
    text = text.strip()
    if not text:
        return None

    # Detect shorthand unit suffix (rb, ribu, k, jt, juta, m, miliar)
    multiplier = Decimal("1")
    compact = re.sub(r"\s+", "", text)
    for pattern, mult in _UNIT_MULTIPLIERS:
        match = pattern.search(compact)
        if match:
            multiplier = mult
            compact = compact[: match.start()]
            break

    if not compact or not re.fullmatch(r"[0-9][0-9\.,]*", compact):
        return None

    number_str = _normalize_number_separators(compact, has_multiplier=multiplier != Decimal("1"))
    if number_str is None:
        return None

    try:
        value = Decimal(number_str) * multiplier
    except InvalidOperation:
        return None

    if negative:
        value = -value
    return quantize_idr(value)


def _normalize_number_separators(raw_num: str, *, has_multiplier: bool) -> str | None:
    """Resolve ambiguity between Indonesian (1.250.000,50) and US (1,250,000.50) separators."""
    dot_count = raw_num.count(".")
    comma_count = raw_num.count(",")

    if dot_count == 0 and comma_count == 0:
        return raw_num

    # Both dot and comma present: whichever appears last is the decimal separator
    if dot_count > 0 and comma_count > 0:
        if raw_num.rfind(",") > raw_num.rfind("."):
            # Indonesian format: 1.250.000,50
            return raw_num.replace(".", "").replace(",", ".")
        # US/International format: 1,250,000.50
        return raw_num.replace(",", "")

    # Only dots present
    if dot_count > 0:
        parts = raw_num.split(".")
        if dot_count > 1:
            # Multiple dots -> thousands separators (e.g. 1.250.000)
            if all(len(p) == 3 for p in parts[1:]):
                return "".join(parts)
            return None
        # Single dot: e.g. "1.250" (thousands in ID) vs "1.5" (decimal with multiplier or cents)
        left, right = parts
        if len(right) == 3 and not has_multiplier:
            # e.g. "1.250" or "25.000" -> Indonesian thousands
            return left + right
        if len(right) == 3 and has_multiplier:
            # e.g. "1.250rb" -> 1,250 * 1,000 = 1,250,000 (standard Indonesian shorthand)
            return left + right
        # e.g. "1.5jt" or "1250000.00" -> decimal
        return raw_num

    # Only commas present
    parts = raw_num.split(",")
    if comma_count > 1:
        # Multiple commas -> US thousands separators (e.g. 1,250,000)
        if all(len(p) == 3 for p in parts[1:]):
            return "".join(parts)
        return None
    left, right = parts
    if len(right) == 3 and not has_multiplier:
        # e.g. "1,250" -> thousands
        return left + right
    # e.g. "1,5jt" or "1250,50" -> Indonesian decimal comma
    return f"{left}.{right}"


def parse_transaction_date(raw: Any) -> date | None:
    """Deterministically parse ISO, DD/MM/YYYY, DD-MM-YYYY, or Indonesian month dates."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw

    text = str(raw).strip()
    if not text:
        return None

    # Standard formats
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    # Indonesian textual month format: "15 Des 2026" or "30 Desember 2026"
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text)
    if m:
        day_s, month_s, year_s = m.groups()
        month_num = INDONESIAN_MONTHS.get(month_s.lower())
        if month_num is not None:
            try:
                return date(int(year_s), month_num, int(day_s))
            except ValueError:
                return None

    return None


def analyze_income_expense_trend(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute exact monthly cashflow metrics, MoM growth/downturn, and top causal drivers.

    Uses Decimal for all monetary totals and percentages (zero float rounding error).
    Uses pandas for grouping/sorting period slices deterministically.
    """
    if not records:
        return {
            "periods": [],
            "latest_period": None,
            "previous_period": None,
            "top_drivers": [],
        }

    normalized_rows: list[dict[str, Any]] = []
    for row in records:
        tx_date = parse_transaction_date(row.get("transaction_date"))
        tx_type = str(row.get("transaction_type") or "").strip().lower()
        amt = parse_currency_idr(row.get("amount"))
        if tx_date is None or tx_type not in {"income", "expense"} or amt is None or amt <= 0:
            continue
        category = str(row.get("category") or "Uncategorized").strip() or "Uncategorized"
        period_label = f"{tx_date.year:04d}-{tx_date.month:02d}"
        normalized_rows.append(
            {
                "period_label": period_label,
                "transaction_date": tx_date,
                "transaction_type": tx_type,
                "category": category,
                "amount": amt,
            }
        )

    if not normalized_rows:
        return {
            "periods": [],
            "latest_period": None,
            "previous_period": None,
            "top_drivers": [],
        }

    df = pd.DataFrame(normalized_rows)
    sorted_periods = sorted(df["period_label"].unique().tolist())

    periods_out: list[dict[str, Any]] = []
    period_category_totals: dict[str, dict[tuple[str, str], Decimal]] = {}
    prev_net_profit: Decimal | None = None

    for period in sorted_periods:
        sub = df[df["period_label"] == period]
        income = Decimal("0.00")
        expense = Decimal("0.00")
        cat_map: dict[tuple[str, str], Decimal] = {}

        for _, r in sub.iterrows():
            amt: Decimal = r["amount"]
            tx_type: str = r["transaction_type"]
            cat: str = r["category"]
            key = (tx_type, cat)
            cat_map[key] = cat_map.get(key, Decimal("0.00")) + amt
            if tx_type == "income":
                income += amt
            else:
                expense += amt

        income = quantize_idr(income)
        expense = quantize_idr(expense)
        net_profit = quantize_idr(income - expense)
        period_category_totals[period] = cat_map

        profit_margin_pct: Decimal | None = None
        if income > Decimal("0.00"):
            profit_margin_pct = quantize_idr((net_profit / income) * HUNDRED)

        growth_rate_pct: Decimal | None = None
        trend_status = "stable"
        if prev_net_profit is not None and prev_net_profit != Decimal("0.00"):
            growth_rate_pct = quantize_idr(
                ((net_profit - prev_net_profit) / abs(prev_net_profit)) * HUNDRED
            )
            if growth_rate_pct > Decimal("2.00"):
                trend_status = "growth"
            elif growth_rate_pct < Decimal("-2.00"):
                trend_status = "downturn"
            else:
                trend_status = "stable"
        elif prev_net_profit is not None and prev_net_profit == Decimal("0.00"):
            if net_profit > Decimal("0.00"):
                trend_status = "growth"
            elif net_profit < Decimal("0.00"):
                trend_status = "downturn"

        dates_in_period = sub["transaction_date"].tolist()
        periods_out.append(
            {
                "period_label": period,
                "start_date": min(dates_in_period).isoformat(),
                "end_date": max(dates_in_period).isoformat(),
                "total_income": str(income),
                "total_expense": str(expense),
                "net_profit": str(net_profit),
                "profit_margin_pct": str(profit_margin_pct) if profit_margin_pct is not None else None,
                "growth_rate_pct": str(growth_rate_pct) if growth_rate_pct is not None else None,
                "trend_status": trend_status,
                "category_breakdown": [
                    {
                        "transaction_type": tx_t,
                        "category": c,
                        "total_amount": str(quantize_idr(val)),
                    }
                    for (tx_t, c), val in sorted(cat_map.items(), key=lambda x: x[1], reverse=True)
                ],
            }
        )
        prev_net_profit = net_profit

    # Causal drivers comparing latest vs previous period
    top_drivers: list[dict[str, Any]] = []
    if len(sorted_periods) >= 2:
        curr_p = sorted_periods[-1]
        prev_p = sorted_periods[-2]
        curr_cats = period_category_totals[curr_p]
        prev_cats = period_category_totals[prev_p]
        all_keys = set(curr_cats.keys()) | set(prev_cats.keys())

        curr_net = Decimal(periods_out[-1]["net_profit"])
        prev_net = Decimal(periods_out[-2]["net_profit"])
        total_profit_delta = curr_net - prev_net

        drivers_raw: list[dict[str, Any]] = []
        for tx_type, category in all_keys:
            curr_val = curr_cats.get((tx_type, category), Decimal("0.00"))
            prev_val = prev_cats.get((tx_type, category), Decimal("0.00"))
            delta = quantize_idr(curr_val - prev_val)
            if delta == Decimal("0.00"):
                continue
            # Impact on net profit: income increase is positive, expense increase is negative
            profit_impact = delta if tx_type == "income" else -delta
            pct_change: Decimal | None = None
            if prev_val != Decimal("0.00"):
                pct_change = quantize_idr((delta / prev_val) * HUNDRED)

            contribution_pct: Decimal | None = None
            if total_profit_delta != Decimal("0.00"):
                contribution_pct = quantize_idr((profit_impact / abs(total_profit_delta)) * HUNDRED)

            drivers_raw.append(
                {
                    "category": category,
                    "transaction_type": tx_type,
                    "previous_amount": str(quantize_idr(prev_val)),
                    "current_amount": str(quantize_idr(curr_val)),
                    "delta_amount": str(delta),
                    "profit_impact": str(quantize_idr(profit_impact)),
                    "pct_change": str(pct_change) if pct_change is not None else None,
                    "contribution_pct": str(contribution_pct) if contribution_pct is not None else None,
                }
            )

        drivers_raw.sort(key=lambda d: abs(Decimal(d["profit_impact"])), reverse=True)
        top_drivers = drivers_raw[:5]

    return {
        "periods": periods_out,
        "latest_period": periods_out[-1],
        "previous_period": periods_out[-2] if len(periods_out) >= 2 else None,
        "top_drivers": top_drivers,
    }


def validate_python_ast(code: str) -> ast.Module:
    """Strictly validate Python source code using AST before subprocess execution.

    Rejects:
      - Any import outside ALLOWED_IMPORTS
      - Any call to BLOCKED_CALLS (open, eval, exec, __import__, getattr, ...)
      - Any dunder attribute access (e.g. .__class__, .__bases__, .__subclasses__)
      - Any reference to BLOCKED_NAMES (__builtins__, etc.)
    """
    if not code or not code.strip():
        raise SandboxSecurityError("Code must not be empty")

    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise SandboxSecurityError(f"Syntax error in analysis code: {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".")[0]
                if root_pkg not in ALLOWED_IMPORTS:
                    raise SandboxSecurityError(f"Import '{alias.name}' is not allowed in sandbox")
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                raise SandboxSecurityError("Relative imports are not allowed in sandbox")
            root_pkg = (node.module or "").split(".")[0]
            if root_pkg not in ALLOWED_IMPORTS:
                raise SandboxSecurityError(f"Import from '{node.module}' is not allowed in sandbox")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                raise SandboxSecurityError(f"Dunder attribute access '{node.attr}' is blocked in sandbox")
        elif isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES or node.id in BLOCKED_CALLS:
                raise SandboxSecurityError(f"Identifier '{node.id}' is blocked in sandbox")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_CALLS:
                raise SandboxSecurityError(f"Call to '{node.func.id}' is blocked in sandbox")

    return tree


_RUNNER_HARNESS = r"""
import json
import sys

try:
    import resource
    _MEM_LIMIT = 256 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (_MEM_LIMIT, _MEM_LIMIT))
except Exception:
    pass

def _main():
    payload = json.loads(sys.stdin.read() or "{}")
    user_code = payload["code"]
    data = payload.get("data", {})

    safe_builtins = {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "enumerate": enumerate,
        "filter": filter,
        "float": float,
        "int": int,
        "isinstance": isinstance,
        "len": len,
        "list": list,
        "map": map,
        "max": max,
        "min": min,
        "pow": pow,
        "print": print,
        "range": range,
        "round": round,
        "set": set,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "zip": zip,
        "Exception": Exception,
        "ValueError": ValueError,
        "ZeroDivisionError": ZeroDivisionError,
        "__import__": __import__,
    }

    ns = {"__builtins__": safe_builtins, "data": data, "result": {}}
    exec(compile(user_code, "<perlica_sandbox>", "exec"), ns, ns)
    out = ns.get("result", {})
    sys.stdout.write(json.dumps({"ok": True, "result": out}, default=str))

_main()
"""


def _minimal_subprocess_env() -> dict[str, str]:
    """Return an isolated environment with zero secrets (preserving SYSTEMROOT on Windows)."""
    if os.name == "nt":
        return {"SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows")}
    return {}


async def execute_analysis_code(
    code: str,
    data: dict[str, Any] | None = None,
    *,
    timeout_seconds: float = 5.0,
) -> SandboxResult:
    """Execute AST-validated Python analysis code inside an isolated subprocess.

    - Enforces AST allowlist before spawning the child process.
    - Runs Python with `-I` (isolated mode) and an empty/minimal environment (no API keys).
    - Kills the process cleanly if execution exceeds `timeout_seconds` (default 5.0s).
    """
    try:
        validate_python_ast(code)
    except SandboxSecurityError as exc:
        return SandboxResult(success=False, error=str(exc))

    stdin_bytes = json.dumps({"code": code, "data": data or {}}, default=str).encode("utf-8")

    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        "-c",
        _RUNNER_HARNESS,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_minimal_subprocess_env(),
    )

    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(input=stdin_bytes),
            timeout=timeout_seconds,
        )
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return SandboxResult(
            success=False,
            error=f"Sandbox execution timed out after {timeout_seconds:.1f}s",
            timed_out=True,
        )

    stdout_text = stdout_bytes.decode("utf-8", errors="replace").strip()
    stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()

    if proc.returncode != 0:
        return SandboxResult(
            success=False,
            stdout=stdout_text,
            error=stderr_text or f"Sandbox exited with code {proc.returncode}",
        )

    # Parse last JSON object from stdout (in case user code printed debug lines)
    try:
        # Harness writes JSON at the end of stdout
        json_start = stdout_text.rfind('{"ok":')
        raw_json = stdout_text[json_start:] if json_start != -1 else stdout_text
        parsed = json.loads(raw_json)
        parsed_res = parsed.get("result")
        output_dict = parsed_res if isinstance(parsed_res, dict) else {"value": parsed_res}
        return SandboxResult(
            success=bool(parsed.get("ok")),
            output=output_dict,
            stdout=stdout_text[:json_start].strip() if json_start > 0 else "",
        )
    except json.JSONDecodeError as exc:
        return SandboxResult(
            success=False,
            stdout=stdout_text,
            error=f"Failed to decode sandbox output JSON: {exc}",
        )


async def run_what_if_simulation(
    baseline_income: Decimal,
    baseline_expense: Decimal,
    adjustments: dict[str, Decimal],
    *,
    custom_code: str | None = None,
    timeout_seconds: float = 5.0,
) -> SandboxResult:
    """Run a deterministic Decimal what-if simulation inside the restricted Python sandbox."""
    if custom_code:
        code = custom_code
    else:
        code = """
from decimal import Decimal, ROUND_HALF_UP

TWO = Decimal("0.01")
HUNDRED = Decimal("100")

def q(v):
    return v.quantize(TWO, rounding=ROUND_HALF_UP)

base_inc = Decimal(str(data["baseline_income"]))
base_exp = Decimal(str(data["baseline_expense"]))
base_profit = q(base_inc - base_exp)

adj = data.get("adjustments", {})
price_pct = Decimal(str(adj.get("price_change_pct", "0")))
volume_pct = Decimal(str(adj.get("volume_change_pct", "0")))
expense_pct = Decimal(str(adj.get("expense_change_pct", "0")))

inc_factor = (HUNDRED + price_pct) / HUNDRED * (HUNDRED + volume_pct) / HUNDRED
exp_factor = (HUNDRED + expense_pct) / HUNDRED

proj_inc = q(base_inc * inc_factor)
proj_exp = q(base_exp * exp_factor)
proj_profit = q(proj_inc - proj_exp)
delta_profit = q(proj_profit - base_profit)

delta_pct = None
if base_profit != Decimal("0.00"):
    delta_pct = str(q((delta_profit / abs(base_profit)) * HUNDRED))

result = {
    "baseline": {
        "total_income": str(q(base_inc)),
        "total_expense": str(q(base_exp)),
        "net_profit": str(base_profit),
    },
    "projected": {
        "total_income": str(proj_inc),
        "total_expense": str(proj_exp),
        "net_profit": str(proj_profit),
    },
    "delta_profit": str(delta_profit),
    "delta_pct": delta_pct,
}
"""
    payload = {
        "baseline_income": str(quantize_idr(baseline_income)),
        "baseline_expense": str(quantize_idr(baseline_expense)),
        "adjustments": {k: str(v) for k, v in adjustments.items()},
    }
    return await execute_analysis_code(code, data=payload, timeout_seconds=timeout_seconds)
