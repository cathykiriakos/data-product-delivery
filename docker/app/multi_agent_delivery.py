"""Command line entry for the seven-agent delivery pipeline.

The pipeline lives in ``delivery.pipeline``. This script stays so existing
commands and the MCP server keep working:

    python multi_agent_delivery.py --use-case-id UC-1 --use-case-file intake.json --platform postgresql
"""

import sys

import _bootstrap  # noqa: F401  (makes delivery importable from a checkout)

from delivery.pipeline.cli import main

if __name__ == "__main__":
    sys.exit(main())
