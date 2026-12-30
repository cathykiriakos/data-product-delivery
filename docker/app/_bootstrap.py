"""Make the shared ``delivery`` package importable for entrypoints in this folder.

In the Docker image the package is copied to ``/app/delivery`` and is already on
the path. In a checkout that has not run ``pip install -e .``, the package sits
two levels up, at the repository root. Import this module first in a script
that is run directly.
"""

import importlib.util
import sys
from pathlib import Path

if importlib.util.find_spec("delivery") is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
