"""ETL tests: a tiny raw folder -> a tiny SQLite database."""

import csv
import shutil
import sqlite3
import uuid
import unittest
from pathlib import Path

from routewise.etl import rebuild

SAMPLE = """C101

VEHICLE
NUMBER     CAPACITY
  2          40

CUSTOMER
CUST NO.  XCOORD.   YCOORD.    DEMAND   READY TIME  DUE DATE   SERVICE   TIME

    0      0          0          0          0        480          0
    1      10         0          20         0        480          5
    2      20         0          20         0        480          5
"""


class EtlTests(unittest.TestCase):
    def test_rebuild_counts(self):
        tmp = Path(__file__).resolve().parent / "_tmp" / uuid.uuid4().hex[:8]
        tmp.mkdir(parents=True)
        try:
            raw = Path(tmp) / "raw"
            (raw / "solomon").mkdir(parents=True)
            (raw / "solomon" / "c101.txt").write_text(SAMPLE, encoding="utf-8")
            with open(raw / "bks_solomon.csv", "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["instance", "vehicles", "distance"])
                writer.writerow(["C101", 2, 40.0])
            db = Path(tmp) / "test.db"

            counts = rebuild(raw_dir=raw, db_path=db, verbose=False)
            self.assertEqual(counts["instances"], 1)
            self.assertEqual(counts["customers"], 2)
            self.assertEqual(counts["vehicles"], 2)
            self.assertEqual(counts["distance_rows"], 9)
            self.assertEqual(counts["best_known"], 1)

            conn = sqlite3.connect(db)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM depot").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM best_known").fetchone()[0], 1)
            conn.close()

            again = rebuild(raw_dir=raw, db_path=db, verbose=False)
            self.assertEqual(again, counts)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
