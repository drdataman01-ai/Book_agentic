"""Lab step 1: create the eleven tables and load the code set.

    python setup_warehouse.py              # local DuckDB file, runs/warehouse.duckdb
    LARKSPUR_WAREHOUSE=bigquery GOOGLE_CLOUD_PROJECT=your-project python setup_warehouse.py
    python setup_warehouse.py --replace    # drop and recreate every table (all runs are lost)
    python setup_warehouse.py --print-ddl  # the BigQuery DDL, as in sql/schema_bigquery.sql
"""
import argparse
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur import codeset                       # noqa: E402
from larkspur.schema import TABLES, bigquery_ddl   # noqa: E402
from larkspur.warehouse import connect             # noqa: E402


def main(args):
    if args.print_ddl:
        print(bigquery_ddl(), end="")
        return
    wh = connect()
    wh.create_tables(replace=args.replace)
    have = wh.scalar("SELECT COUNT(*) AS n FROM ref_code_set WHERE code_set = @cs", cs=codeset.CODE_SET)
    if not have:
        wh.load("ref_code_set", codeset.rows())
    n = wh.scalar("SELECT COUNT(*) AS n FROM ref_code_set")
    print(f"{wh.name}: {len(TABLES)} tables ready; ref_code_set holds {n} codes ({codeset.CODE_SET})")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replace", action="store_true")
    p.add_argument("--print-ddl", action="store_true")
    main(p.parse_args())
