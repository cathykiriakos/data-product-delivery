"""Set up the platform schema. The work is in ``delivery.persistence.setup``.

    python schema_setup.py              # create what is missing, seed empty pick lists
    python schema_setup.py --recreate   # drop the platform schema first
"""

import sys

import _bootstrap  # noqa: F401  (makes delivery importable from a checkout)

from delivery.persistence.setup import main

if __name__ == "__main__":
    sys.exit(main())
