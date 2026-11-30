from io import BytesIO
from urllib.parse import unquote, urlsplit

import pyvo
import requests
from astropy.io.votable import parse


def choose(options):
    if not options:
        raise ValueError("No matches found.")
    if len(options) == 1:
        return 0

    for i, option in enumerate(options, start = 1):
        print(f"{i}. {option}")

    while True:
        answer = input("Choose a number: ").strip()
        if answer.isdecimal() and 1 <= int(answer) <= len(options):
            return int(answer) - 1


def find_catalogues(paper):
    if "://" in paper:
        path = unquote(urlsplit(paper).path)
        paper = path.split("/abs/")[1].split("/")[0]

    bibcode = paper.strip().replace("'", "''")
    registry = pyvo.dal.TAPService("https://dc.g-vo.org/tap")

    return registry.search(f"""
        SELECT res_title, reference_url
        FROM rr.resource
        WHERE ivoid LIKE 'ivo://cds.vizier/%'
          AND source_value = '{bibcode}'
    """).to_table()


def vizier(source, **params):
    response = requests.get(
        "https://vizier.cfa.harvard.edu/viz-bin/votable",
        params = {"-source": source, **params},
        timeout = 30,
    )
    response.raise_for_status()
    return parse(BytesIO(response.content))


def read_targets(paper):
    catalogues = find_catalogues(paper)
    index = choose(list(catalogues["res_title"]))
    catalogue = catalogues[index]
    print(catalogue["res_title"])

    source = catalogue["reference_url"].split("/cat/")[-1]
    tables = list(vizier(source, **{"-out.max": 1}).iter_tables())
    index = choose([f"{table.name} | {table.description or ''}" for table in tables])

    result = vizier(tables[index].name, **{
        "-out.max": "unlimited",
        "-out.add": "_RAJ,_DEJ",
        "-oc.form": "dec",
    })
    stars = result.get_first_table().to_table(use_names_over_ids = True)

    name = "Name"
    if name not in stars.colnames:
        print(", ".join(stars.colnames))
        name = input("Star name column: ").strip()

    targets = stars[[name, "_RAJ2000", "_DEJ2000"]].to_pandas()
    targets.columns = ["Name", "ra", "dec"]
    targets = targets.dropna()
    print(f"{len(targets)} targets with names and coordinates")
    return targets, tables[index].name


if __name__ == "__main__":
    paper = input("ADS link or bibcode: ").strip()
    stars, source = read_targets(paper)
    print(stars.head())