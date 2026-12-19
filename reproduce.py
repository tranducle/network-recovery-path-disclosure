"""Reconstruct the tables and plot coordinates using only the bundled data."""

import json
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    sys.path.insert(0, str(ROOT / "src"))
    from recovery.experiments import reproduce

    manifest = json.loads((ROOT / "DATA_MANIFEST.json").read_bytes())
    for item in manifest["files"]:
        path = ROOT / item["path"]
        if sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"Unexpected input checksum for {path.name}")
    result = reproduce(ROOT / "data", ROOT / "build", ROOT / "tests/reference.json")
    print(f"Verified {len(result)} tables and {sum(map(len, result.values()))} rows")
    print(
        "Verified the field restrictions, cost grid, prefix shapes, service decisions and both plot series"
    )
    print("Read the table rows in build/tables.json")


if __name__ == "__main__":
    main()
