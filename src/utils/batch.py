from pathlib import Path
from subprocess import CalledProcessError

from utils.eso import download_fits
from utils.molecfit import run_molecfit
from utils.normalize import normalize, save_normalized_spectrum


def choose_count(total):
    while True:
        answer = input("How many observations? [number / all / q]: ").strip().lower()

        if answer in ("", "q"):
            return 0
        if answer == "all":
            return total
        if answer.isdecimal() and 1 <= int(answer) <= total:
            return int(answer)

        print(f"Enter a number from 1 to {total}, all, or q.")


def run_batch(jobs):
    total = len(jobs)
    failed = 0

    for i, job in enumerate(jobs.itertuples(index = False), start = 1):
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