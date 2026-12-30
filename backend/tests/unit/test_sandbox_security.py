"""Security and determinism tests for the AST-validated 5-second Python sandbox."""

from __future__ import annotations

import time
from decimal import Decimal

import pytest

from app.tools.sandbox import (
    SandboxSecurityError,
    execute_analysis_code,
    run_what_if_simulation,
    validate_python_ast,
)


@pytest.mark.parametrize(
    "malicious_code",
    [
        "import os\nresult = {'x': os.getcwd()}",
        "import sys\nresult = {'x': sys.path}",
        "import subprocess\nresult = {}",
        "import socket\nresult = {}",
        "from pathlib import Path\nresult = {'p': str(Path('.'))}",
        "x = __import__('os')\nresult = {}",
        "f = open('/etc/passwd')\nresult = {}",
        "result = {'x': eval('1+1')}",
        "exec('import os')\nresult = {}",
        "result = {'x': ().__class__.__bases__}",
    ],
)
def test_validate_python_ast_blocks_dangerous_code(malicious_code: str) -> None:
    with pytest.raises(SandboxSecurityError):
        validate_python_ast(malicious_code)


async def test_execute_analysis_code_rejects_blocked_import_without_running() -> None:
    res = await execute_analysis_code("import os\nresult = {'env': dict(os.environ)}")
    assert res.success is False
    assert res.error is not None
    assert "not allowed" in res.error


async def test_execute_analysis_code_enforces_timeout() -> None:
    t0 = time.monotonic()
    res = await execute_analysis_code("while True:\n    pass", timeout_seconds=1.0)
    elapsed = time.monotonic() - t0
    assert res.success is False
    assert res.timed_out is True
    assert res.error is not None and "timed out" in res.error
    assert elapsed < 3.0


async def test_run_what_if_simulation_exact_decimal() -> None:
    res = await run_what_if_simulation(
        baseline_income=Decimal("50000000.00"),
        baseline_expense=Decimal("30000000.00"),
        adjustments={
            "price_change_pct": Decimal("10"),
            "volume_change_pct": Decimal("0"),
            "expense_change_pct": Decimal("-10"),
        },
        timeout_seconds=5.0,
    )
    assert res.success is True
    # Income: 50M * 1.10 = 55M; Expense: 30M * 0.90 = 27M; Net: 28M (delta +8M = +40.00%)
    assert res.output["projected"]["total_income"] == "55000000.00"
    assert res.output["projected"]["total_expense"] == "27000000.00"
    assert res.output["projected"]["net_profit"] == "28000000.00"
    assert res.output["delta_profit"] == "8000000.00"
    assert res.output["delta_pct"] == "40.00"
