"""Store use cases from a folder of CSV files. The work is in ``delivery.persistence.seed``.

    python csv_bulk_loader.py --dir /app/seed
    python csv_bulk_loader.py --dir /app/seed --use-case-id UC-1
"""

import sys

import _bootstrap  # noqa: F401  (makes delivery importable from a checkout)

from delivery.persistence.seed import main

if __name__ == "__main__":
    sys.exit(main())
