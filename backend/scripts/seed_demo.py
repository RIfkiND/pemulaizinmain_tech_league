"""PERLICA local demo database seeder entrypoint.

In Phase 2, delegates to `scripts.seed_users` to seed the 4 RBAC demo users and
print ready-to-use JWT tokens. Phase 3 extends demo seeding with 6 months of
synthetic MSME transaction and ledger data.
"""

from __future__ import annotations

from scripts.seed_users import main

if __name__ == "__main__":
    main()
