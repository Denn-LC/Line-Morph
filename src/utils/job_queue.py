import sqlite3
from contextlib import closing

import pandas as pd

from utils.snapshot import publish_snapshot


def load_queue(jobs = None, source = None):
    with closing(sqlite3.connect("data/line_morph.sqlite")) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS queue (
                dp_id TEXT NOT NULL,
                name TEXT NOT NULL,
                source TEXT NOT NULL,
                PRIMARY KEY (dp_id, source)
            )
        """)

        if jobs is not None:
            db.executemany("""
                INSERT INTO queue (dp_id, name, source) VALUES (?, ?, ?)
                ON CONFLICT (dp_id, source) DO NOTHING
            """, (
                (job.dp_id, job.Name.strip(), source)
                for job in jobs.itertuples(index = False)
            ))

        queue_changed = db.total_changes > 0
        queue = pd.read_sql_query(
            "SELECT dp_id, name AS Name FROM queue ORDER BY rowid", db
        ).drop_duplicates("dp_id")

        has_observations = db.execute("""
            SELECT 1 FROM sqlite_master
            WHERE type = 'table' AND name = 'observations'
        """).fetchone()

        saved = set()
        if has_observations:
            saved = {row[0] for row in db.execute("SELECT product_id FROM observations")}

    if queue_changed:
        publish_snapshot()

    pending = queue[~queue["dp_id"].isin(saved)]
    print(f"{len(queue)} observations | {len(queue) - len(pending)} saved | {len(pending)} pending")
    return pending