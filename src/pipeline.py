from utils.batch import choose_count, run_batch
from utils.eso import build_jobs, jobs_from_paper
from utils.job_queue import load_queue


def main():
    paper = input("ADS link or bibcode / local / Enter for saved queue: ").strip()

    if paper == "local":
        pending = load_queue(build_jobs(), "local catalogues")
    elif paper:
        jobs, source = jobs_from_paper(paper)
        pending = load_queue(jobs, source)
    else:
        pending = load_queue()

    if pending.empty:
        return

    count = choose_count(len(pending))
    if count:
        run_batch(pending.head(count))


if __name__ == "__main__":
    main()