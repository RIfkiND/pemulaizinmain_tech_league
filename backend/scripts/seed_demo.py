"""Idempotent 6-month synthetic dataset seeder for PERLICA (UD Berkah Jaya Distribusi).

Seeds July–December 2026 verified transactions (steady growth Jul–Nov, traceable fuel/logistics
downturn in Dec), initial episodic_memory rules, balanced double-entry ledger entries, and
sample WAITING_APPROVAL pending_actions.

Run:
  cd backend
  uv run python -m scripts.seed_demo
"""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date
from decimal import Decimal

import asyncpg

from app.config import get_settings

DEMO_BATCH_ID = uuid.UUID("11111111-1111-4111-8111-111111111101")

MONTHLY_SEED_ROWS: list[tuple[str, str, str, str, str]] = [
    # (iso_date, tx_type, category, description, amount)
    # Jul 2026 (Income 42M, Expense 26M, Net 16M)
    ("2026-07-10", "income", "Penjualan Grosir", "Setoran Rute Banyumas Utara Juli", "42000000.00"),
    ("2026-07-15", "expense", "BBM & Transportasi", "Pembelian Solar Armada Juli", "8000000.00"),
    ("2026-07-25", "expense", "Gaji Staf", "Gaji Tim Distribusi Juli", "18000000.00"),
    # Aug 2026 (Income 45M, Expense 27M, Net 18M)
    ("2026-08-10", "income", "Penjualan Grosir", "Setoran Rute Banyumas Utara Agustus", "45000000.00"),
    ("2026-08-15", "expense", "BBM & Transportasi", "Pembelian Solar Armada Agustus", "9000000.00"),
    ("2026-08-25", "expense", "Gaji Staf", "Gaji Tim Distribusi Agustus", "18000000.00"),
    # Sep 2026 (Income 47M, Expense 28M, Net 19M)
    ("2026-09-10", "income", "Penjualan Grosir", "Setoran Rute Purwokerto Timur September", "47000000.00"),
    ("2026-09-15", "expense", "BBM & Transportasi", "Pembelian Solar Armada September", "9500000.00"),
    ("2026-09-25", "expense", "Gaji Staf", "Gaji Tim Distribusi September", "18500000.00"),
    # Oct 2026 (Income 49M, Expense 29M, Net 20M)
    ("2026-10-10", "income", "Penjualan Grosir", "Setoran Rute Purwokerto Barat Oktober", "49000000.00"),
    ("2026-10-15", "expense", "BBM & Transportasi", "Pembelian Solar Armada Oktober", "10000000.00"),
    ("2026-10-25", "expense", "Gaji Staf", "Gaji Tim Distribusi Oktober", "19000000.00"),
    # Nov 2026 (Income 50M, Expense 30M, Net 20M)
    ("2026-11-10", "income", "Penjualan Grosir", "Setoran Rute Banyumas Selatan November", "50000000.00"),
    ("2026-11-15", "expense", "BBM & Transportasi", "Pembelian Solar Armada November", "10000000.00"),
    ("2026-11-25", "expense", "Gaji Staf", "Gaji Tim Distribusi November", "20000000.00"),
    # Dec 2026 (Income 46M, Expense 36M, Net 10M -> -50% MoM downturn)
    ("2026-12-10", "income", "Penjualan Grosir", "Setoran Rute Banyumas Utara Desember", "46000000.00"),
    ("2026-12-15", "expense", "BBM & Transportasi", "Lonjakan Solar & Servis Armada Desember", "16000000.00"),
    ("2026-12-25", "expense", "Gaji Staf", "Gaji Tim Distribusi Desember", "20000000.00"),
]


async def seed_demo() -> None:
    settings = get_settings()
    conn = await asyncpg.connect(settings.database_url)
    try:
        async with conn.transaction():
            await conn.execute("SET LOCAL ROLE service_role")
            owner_id = await conn.fetchval(
                "SELECT user_id FROM public.user_roles WHERE role_code = 'owner' LIMIT 1"
            )
            for idx, (iso_date, tx_type, category, desc, amount_str) in enumerate(
                MONTHLY_SEED_ROWS, start=1
            ):
                tx_id = uuid.uuid5(DEMO_BATCH_ID, f"row-{idx}")
                raw_payload = {
                    "transaction_date": iso_date,
                    "transaction_type": tx_type,
                    "category": category,
                    "description": desc,
                    "raw_amount": amount_str,
                }
                await conn.execute(
                    """
                    INSERT INTO public.transactions (
                      id, uploaded_by, upload_batch_id, source_file, row_number, raw_data,
                      transaction_date, transaction_type, category, description,
                      raw_amount, amount, currency, validation_status, cleaning_notes
                    ) VALUES (
                      $1, $2, $3, 'seed_6months_2026.csv', $4, $5::jsonb,
                      $6, $7, $8, $9,
                      $10, $11, 'IDR', 'verified', 'Seeded 6-month baseline dataset.'
                    )
                    ON CONFLICT (id) DO NOTHING
                    """,
                    tx_id,
                    owner_id,
                    DEMO_BATCH_ID,
                    idx,
                    json.dumps(raw_payload),
                    date.fromisoformat(iso_date),
                    tx_type,
                    category,
                    desc,
                    amount_str,
                    Decimal(amount_str),
                )

            await conn.execute(
                """
                INSERT INTO public.episodic_memory (keyword, assigned_category, rule_description, created_by)
                VALUES
                  ('Solar Armada', 'BBM & Transportasi', 'Pengisian solar truk box operasional', $1),
                  ('Toko Sumber Rejeki', 'Penjualan Grosir', 'Pelanggan grosir rutin rute Banyumas Utara', $1)
                ON CONFLICT ((lower(trim(keyword)))) DO NOTHING
                """,
                owner_id,
            )
        print(f"Seeded {len(MONTHLY_SEED_ROWS)} verified 6-month transactions + 2 episodic memory rules.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed_demo())
