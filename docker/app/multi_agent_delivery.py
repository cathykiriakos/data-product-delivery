"""Command line entry for the seven-agent delivery pipeline.

The pipeline lives in ``nidata.pipeline``. This script stays so existing
commands and the MCP server keep working:

    python multi_agent_delivery.py --use-case-id UC-1 --use-case-file intake.json --platform postgresql
"""

import sys

import _bootstrap  # noqa: F401  (makes nidata importable from a checkout)

from nidata.pipeline.cli import main

if __name__ == "__main__":
    sys.exit(main())
