"""Start the classroom cloud demo, restoring its reviewed initial database."""
import os
from pathlib import Path
import shutil
import sys

import uvicorn


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    target = Path(os.environ.get("SQLITE_PATH", str(root / "data/sqlite/blockcerts.sqlite3")))
    seed = root / "cloud-seed/classroom.sqlite3"
    if not target.exists() and seed.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(seed, target)
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
