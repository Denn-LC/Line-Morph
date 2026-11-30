import sqlite3
import pandas as pd
from contextlib import closing
from pathlib import Path
from subprocess import CalledProcessError

import astropy.units as u
import pyvo
from astropy.coordinates import SkyCoord

from utils.eso import build_jobs, download_fits
from utils.molecfit import run_molecfit
from utils.normalize import normalize, save_normalized_spectrum
from utils.papers import read_targets


def jobs_from_paper(paper):
    stars, source = read_targets(paper)
    print("Finding matching ESO observations...", flush = True)

    eso = pyvo.dal.TAPService("https://archive.eso.org/tap_obs")
    result = eso.search("""
        SELECT dp_id, s_ra, s_dec
        FROM ivoa.ObsCore
        WHERE instrument_name = 'XSHOOTER'
          AND dataproduct_type = 'spectrum'
          AND em_min <= 1.075e-6
          AND em_max >= 1.090e-6
          AND s_ra IS NOT NULL
          AND s_dec IS NOT NULL
    """, maxrec = 100000)

    if result.query_status[0] == "OVERFLOW":
        raise ValueError("ESO truncated the observation list")

    observations = result.to_table().to_pandas()
    star_coords = SkyCoord(stars["ra"].to_numpy(), stars["dec"].to_numpy(), unit = u.deg)
    obs_coords = SkyCoord(observations["s_ra"].to_numpy(), observations["s_dec"].to_numpy(), unit = u.deg)

    index, separation, _ = obs_coords.match_to_catalog_sky(star_coords)
    observations["Name"] = stars["Name"].to_numpy()[index]
    jobs = observations.loc[separation < 5 * u.arcsec, ["Name", "dp_id"]]
    return jobs.drop_duplicates("dp_id").sort_values("dp_id"), source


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
            db.executemany(
                "INSERT INTO queue (dp_id, name, source) VALUES (?, ?, ?) "
                "ON CONFLICT (dp_id, source) DO NOTHING",
                ((job.dp_id, job.Name.strip(), source) for job in jobs.itertuples())
            )

        queue = pd.read_sql_query(
            "SELECT dp_id, name AS Name FROM queue ORDER BY rowid", db
        ).drop_duplicates("dp_id")

        has_observations = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'observations'"
        ).fetchone()

        saved = set()
        if has_observations:
            saved = {row[0] for row in db.execute("SELECT product_id FROM observations")}

    pending = queue[~queue["dp_id"].isin(saved)]
    print(f"{len(queue)} observations | {len(queue) - len(pending)} saved | {len(pending)} pending")
    return pending

def main():
    choice = input("ADS link or bibcode / local / Enter for saved queue: ").strip()

    if choice == "local":
        pending = load_queue(build_jobs(), "local catalogues")
    elif choice:
        jobs, source = jobs_from_paper(choice)
        pending = load_queue(jobs, source)
    else:
        pending = load_queue()

    if pending.empty:
        return

    while True:
        choice = input("How many observations? [number / all / q] ").strip().lower()
        if choice in ("", "q"):
            return
        if choice == "all":
            break
        if choice.isdecimal() and 1 <= int(choice) <= len(pending):
            pending = pending.head(int(choice))
            break
        print(f"Enter a number from 1 to {len(pending)}, all, or q.")

    total = len(pending)
    failed = 0

    for i, job in enumerate(pending.itertuples(index = False), start = 1):
        name = job.Name.strip()
        star_id = name.lower().replace(" ", "").replace("/", "_")
        product_id = job.dp_id
        print(f"\r\033[K{i}/{total} | {name} | {product_id}", end = "", flush = True)

        try:
            original = download_fits(product_id, star_id)
            corrected = run_molecfit(original, star_id)
            spectrum = normalize(corrected)
        except (OSError, ValueError, KeyError, CalledProcessError) as error:
            log = Path("data/logs") / f"{product_id}.log"
            log.parent.mkdir(parents = True, exist_ok = True)
            details = error.stdout if isinstance(error, CalledProcessError) else ""
            log.write_text(f"{error}\n{details or ''}")
            print(f" | failed, see {log}")
            failed += 1
            continue

        save_normalized_spectrum(spectrum, star_id, product_id, corrected)

    print(f"\r\033[KFinished. {total - failed} saved | {failed} failed")

if __name__ == "__main__":
    main()