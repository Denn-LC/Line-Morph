from utils.eso import build_jobs, download_fits
from utils.molecfit import run_molecfit
from utils.normalize import normalize, save_normalized_spectrum


def main(limit = 1):
    jobs = build_jobs()
    print(f"Found {len(jobs)} products", flush = True)

    for job in jobs.iloc[:limit].itertuples(index = False):
        product_id = job.dp_id
        star_id = job.Name.strip().lower().replace(" ", "")
        print(f"Processing {star_id}: {product_id}", flush = True)

        original = download_fits(product_id, star_id)
        corrected = run_molecfit(original, star_id)
        spectrum = normalize(corrected)
        save_normalized_spectrum(spectrum, star_id, product_id, corrected)

        print(f"Saved {star_id}: {product_id}")


if __name__ == "__main__":
    main(limit = 1)