from pathlib import Path
from urllib.request import urlretrieve

import astropy.units as u
import pandas as pd
import pyvo
from astropy.coordinates import SkyCoord

from utils.match_stars import match_stars
from utils.papers import read_targets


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
    obs_coords = SkyCoord(
        observations["s_ra"].to_numpy(),
        observations["s_dec"].to_numpy(),
        unit = u.deg,
    )

    index, separation, _ = obs_coords.match_to_catalog_sky(star_coords)
    observations["Name"] = stars["Name"].to_numpy()[index]

    jobs = observations.loc[separation < 5 * u.arcsec, ["Name", "dp_id"]]
    return jobs.drop_duplicates("dp_id").sort_values("dp_id"), source


def download_fits(product_id, star_id):
    path = Path("data/spectra") / star_id / "NIR" / f"{product_id}.fits"

    if not path.exists():
        path.parent.mkdir(parents = True, exist_ok = True)
        partial = path.with_suffix(".fits.part")
        url = f"https://dataportal.eso.org/dataPortal/file/{product_id}"

        urlretrieve(url, partial)
        partial.replace(path)

    return path