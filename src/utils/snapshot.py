import os
import sqlite3
from contextlib import closing
from pathlib import Path


def publish_snapshot():
    folder = os.getenv("LINE_MORPH_SYNC_DIR")
    if not folder:
        return

    target = Path(folder) / "line_morph_analysis.sqlite"
    temporary = target.with_suffix(".partial")

    with closing(sqlite3.connect("file:data/line_morph.sqlite?mode=ro", uri = True)) as source:
        with closing(sqlite3.connect(temporary)) as copy:
            source.backup(copy)

    temporary.replace(target)