"""Parser tests for the benchmark text files."""

import shutil
import uuid
import unittest
from pathlib import Path

from routewise.instances import parse_instance, parse_text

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


class InstanceParserTests(unittest.TestCase):
    def test_parse_text(self):
        instance = parse_text(SAMPLE, "C101")
        self.assertEqual(instance.name, "C101")
        self.assertEqual(instance.vehicle_count, 2)
        self.assertEqual(instance.capacity, 40)
        self.assertEqual(instance.depot.customer_id, 0)
        self.assertEqual(instance.n_customers, 2)
        self.assertEqual(instance.customers[0].demand, 20)
        self.assertAlmostEqual(instance.customers[1].x, 20.0)

    def test_parse_file_takes_name_from_stem(self):
        tmp = Path(__file__).resolve().parent / "_tmp" / uuid.uuid4().hex[:8]
        tmp.mkdir(parents=True)
        try:
            path = Path(tmp) / "c101.txt"
            path.write_text(SAMPLE, encoding="utf-8")
            instance = parse_instance(path)
            self.assertEqual(instance.name, "C101")
            self.assertEqual(instance.n_customers, 2)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_garbage_input_raises(self):
        with self.assertRaises(ValueError):
            parse_text("nothing here", "bad")


if __name__ == "__main__":
    unittest.main()
