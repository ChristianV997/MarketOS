"""Run the local, read-only MarketOS operator dashboard."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.monitoring.operator_dashboard import main


if __name__ == "__main__":
    raise SystemExit(main())
