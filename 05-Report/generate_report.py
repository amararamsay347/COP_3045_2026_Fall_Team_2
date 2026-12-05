"""Run automated transaction report generation."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.reporting import main

if __name__ == "__main__":
    main()
