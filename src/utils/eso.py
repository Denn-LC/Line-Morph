from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd

from utils.match_stars import match_stars


def paper_jobs(paper, ra_col, dec_col):
    path = Path("data/catalogues") / paper

    observations = match_stars(
        path.with_suffix(".csv"),
        path.with_name(f"{path.name}_observations.csv"),
        ra_col,
        dec_col,
        instrument = "XSHOOTER",
    )

    ranges = observations["spec_range"]
    lower = ranges.str.extract(r"gte:\s*([\d.]+)", expand = False).astype(float)
    upper = ranges.str.extract(r"lte:\s*([\d.]+)", expand = False).astype(float)
    covers_line = (lower <= 1075) & (upper >= 1090)

    return observations.loc[covers_line, ["Name", "dp_id"]]


def build_jobs():
    fairlamb = paper_jobs("fairlamb/fairlamb_2015", "RAJ2000", "DEJ2000")
    vioque = paper_jobs("vioque/vioque_2018", "RAICRS", "DEICRS")

    return pd.concat([fairlamb, vioque]).drop_duplicates("dp_id")


def download_fits(product_id, star_id):
    path = Path("data/spectra") / star_id / "NIR" / f"{product_id}.fits"

    if not path.exists():
        path.parent.mkdir(parents = True, exist_ok = True)
        partial = path.with_suffix(".fits.part")
        url = f"https://dataportal.eso.org/dataPortal/file/{product_id}"

        urlretrieve(url, partial)
        partial.replace(path)

    return path