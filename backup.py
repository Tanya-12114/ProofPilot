"""Run: python backup.py DEST_DIR  (copies the database safely, then the photos)."""
import os, shutil, sqlite3, sys, time
from pathlib import Path
src = Path(os.getenv("DATA_DIR", "data"))
dest = Path(sys.argv[1]) / time.strftime("%Y%m%d-%H%M%S")
dest.mkdir(parents=True)
a, b = sqlite3.connect(src / "saathi.db"), sqlite3.connect(dest / "saathi.db")
a.backup(b)
b.close(); a.close()
for photo in src.glob("*.jpg"):
    shutil.copy2(photo, dest)
print("Backup written to", dest)
