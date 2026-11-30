import sys
from pathlib import Path

# Allow running `python bot.py` directly from project root
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from d2_tb.main import main

if __name__ == "__main__":
    main()
