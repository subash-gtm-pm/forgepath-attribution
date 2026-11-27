"""Score account journeys with Markov and Shapley and write the dbt source parquet."""

from __future__ import annotations

import duckdb

from forgepath.config import CREDITS_PATH, WAREHOUSE_PATH
from forgepath.score import score_journeys


def main() -> None:
    if not WAREHOUSE_PATH.exists():
        raise SystemExit(f"Warehouse not found at {WAREHOUSE_PATH}. Run dbt first.")
    connection = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)
    try:
        frame = connection.execute("select * from intermediate.int_markov_paths").fetchdf()
    finally:
        connection.close()
    scored = score_journeys(frame)
    CREDITS_PATH.parent.mkdir(parents=True, exist_ok=True)
    scored.to_parquet(CREDITS_PATH, index=False)
    print(f"Wrote {len(scored)} credit rows to {CREDITS_PATH}")


if __name__ == "__main__":
    main()
