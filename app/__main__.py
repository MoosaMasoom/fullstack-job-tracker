"""Entry point:  python -m app [--seed] [--stats] [--port 8000] [--db jobs.sqlite3]

--seed   insert fictional demo data (only into an empty database)
--stats  print dashboard stats as JSON and exit (used for docs/demo-output.txt)
With neither flag (or with --seed alone) the web server starts.
"""
from __future__ import annotations

import argparse
import json

from .db import JobStore
from .seed import seed_demo_data
from .server import serve


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app", description="Fullstack Job Tracker (stdlib only)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="jobs.sqlite3")
    parser.add_argument("--seed", action="store_true", help="insert fictional demo data if DB is empty")
    parser.add_argument("--stats", action="store_true", help="print stats JSON and exit")
    args = parser.parse_args(argv)

    if args.seed or args.stats:
        store = JobStore(args.db)
        try:
            if args.seed:
                inserted = seed_demo_data(store)
                print(f"Seeded {inserted} fictional demo application(s) into {args.db}")
            if args.stats:
                print(json.dumps(store.stats(), indent=2))
                return 0
        finally:
            store.close()
    serve(args.host, args.port, args.db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
