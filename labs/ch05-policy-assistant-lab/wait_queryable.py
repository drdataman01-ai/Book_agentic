"""Poll a search index until it answers, and report how long that took (Lab step 2)."""
import argparse
import time

from app.search_backend import search

parser = argparse.ArgumentParser()
parser.add_argument("--index", choices=["grounded", "sample"], required=True)
parser.add_argument("--every", type=int, default=30)
args = parser.parse_args()
FILTER = 'country: ANY("UK", "GLOBAL") AND audience: ANY("all") AND grade_band: ANY("all")'

start = time.time()
while True:
    try:
        hits = search("annual leave", filter=FILTER if args.index == "grounded" else None,
                      top_k=3, index=args.index)
    except Exception as exc:          # not ready yet, or the schema is still being applied
        hits, error = [], exc
    else:
        error = None
    if hits:
        print(f"{args.index}: queryable after {(time.time() - start) / 60:.1f} more minutes; "
              f"top hit {hits[0]['doc_id']} §{hits[0]['section']}")
        break
    print(f"  not yet{f' ({type(error).__name__})' if error else ''} ...")
    time.sleep(args.every)
