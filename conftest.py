"""
Root conftest.py — shared pytest configuration for all test suites.

Adds the repo root and schemas directory to sys.path so every test
can do bare `from shared.xxx import ...` and `from canonical_schemas import ...`
without needing individual path hacks.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "schemas"))
