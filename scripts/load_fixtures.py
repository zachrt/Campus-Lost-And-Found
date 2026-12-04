import argparse
import subprocess
import sys
from pathlib import Path

from db.storage import StorageBackend

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "synthetic_items.csv"
GENERATOR_SCRIPT = ROOT / "generate_data.py"


def main() -> None:
    parser = argparse.ArgumentParser(description="Load synthetic lost-and-found items into DB.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="Path to synthetic_items.csv")
    parser.add_argument(
        "--generate-if-missing",
        action="store_true",
        help="Run generate_data.py if CSV does not exist",
    )
    args = parser.parse_args()

    if not args.csv.exists() and args.generate_if_missing and GENERATOR_SCRIPT.exists():
        subprocess.run([sys.executable, str(GENERATOR_SCRIPT)], check=True)

    if not args.csv.exists():
        raise FileNotFoundError(f"Fixture CSV not found at {args.csv}")

    storage = StorageBackend()
    count = storage.bulk_load_csv(args.csv)
    print(f"Loaded {count} new records from {args.csv} into {storage.sqlite_path if not storage.use_postgres else storage.database_url}")


if __name__ == "__main__":
    main()