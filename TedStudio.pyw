"""Double-click to start TED Studio (no console window)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tedstudio.app import main  # noqa: E402

main()
