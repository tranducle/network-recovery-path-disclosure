"""Run the optional local timing experiment on Linux."""

import sys
from pathlib import Path

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / "src"))
    from recovery.benchmark import measure

    print("Median of 20 block medians in microseconds on this machine")
    for policy, value in measure(root / "data").items():
        print(f"{policy:15} {value:8.1f}")
