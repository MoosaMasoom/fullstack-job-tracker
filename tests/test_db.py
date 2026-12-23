import unittest

from app.db import JobStore, ValidationError
from app.seed import DEMO_APPLICATIONS, seed_demo_data


class JobStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = JobStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_create_and_get(self):
        created = self.store.create({"company": "Acme (fictional)", "role": "IT Support",
                                     "status": "applied", "applied_date": "2026-12-01"})
        self.assertEqual(created["company"], "Acme (fictional)")
        self.assertEqual(self.store.get(created["id"])["role"], "IT Support")
        self.assertTrue(created["created_at"])

    def test_create_requires_company_and_role(self):
        with self.assertRaises(ValidationError):
            self.store.create({"role": "IT Support"})
        with self.assertRaises(ValidationError):
            self.store.create({"company": "  ", "role": "IT Support"})

    def test_invalid_status_rejected(self):
        with self.assertRaises(ValidationError):
            self.store.create({"company": "A", "role": "B", "status": "hired-ish"})

    def test_unknown_field_rejected(self):
        with self.assertRaises(ValidationError):
            self.store.create({"company": "A", "role": "B", "password": "nope"})

    def test_salary_validation(self):
        with self.assertRaises(ValidationError):
            self.store.create({"company": "A", "role": "B", "salary_min": 90000, "salary_max": 50000})
        with self.assertRaises(ValidationError):
            self.store.create({"company": "A", "role": "B", "salary_min": -1})
        with self.assertRaises(ValidationError):
            self.store.create({"company": "A", "role": "B", "salary_min": "lots"})

    def test_bad_date_rejected(self):
        with self.assertRaises(ValidationError):
            self.store.create({"company": "A", "role": "B", "applied_date": "01/12/2026"})

    def test_update_and_delete(self):
        created = self.store.create({"company": "A", "role": "B", "status": "applied"})
        updated = self.store.update(created["id"], {"status": "interview",
                                                    "interview_date": "2026-12-20"})
        self.assertEqual(updated["status"], "interview")
        self.assertIsNone(self.store.update(9999, {"status": "offer"}))
        self.assertTrue(self.store.delete(created["id"]))
        self.assertFalse(self.store.delete(created["id"]))
        self.assertIsNone(self.store.get(created["id"]))

    def test_update_salary_cross_check(self):
        created = self.store.create({"company": "A", "role": "B",
                                     "salary_min": 60000, "salary_max": 70000})
        with self.assertRaises(ValidationError):
            self.store.update(created["id"], {"salary_min": 80000})

    def test_search_and_filters(self):
        seed_demo_data(self.store)
        self.assertEqual(len(self.store.list(status="applied")), 2)
        self.assertEqual(len(self.store.list(company="waikato")), 1)  # case-insensitive
        self.assertEqual(len(self.store.list(q="cloud engineer")), 1)  # role match
        self.assertEqual(len(self.store.list(q="fictional", status="offer")), 1)  # combined
        self.assertEqual(self.store.list(q="no-such-thing"), [])
        with self.assertRaises(ValidationError):
            self.store.list(status="bogus")

    def test_stats_on_seed_data(self):
        seed_demo_data(self.store)
        stats = self.store.stats()
        self.assertEqual(stats["total"], len(DEMO_APPLICATIONS))
        self.assertEqual(stats["by_status"]["applied"], 2)
        self.assertEqual(stats["submitted"], 6)    # excl. wishlist + withdrawn
        self.assertEqual(stats["responded"], 4)    # screening+interview+offer+rejected
        self.assertAlmostEqual(stats["response_rate"], 4 / 6, places=4)
        self.assertEqual(stats["interviews"], 2)   # interview row + offer row w/ date
        self.assertEqual(stats["offers"], 1)

    def test_stats_empty_db(self):
        stats = self.store.stats()
        self.assertEqual(stats["total"], 0)
        self.assertEqual(stats["response_rate"], 0.0)

    def test_seed_refuses_double_seed(self):
        self.assertEqual(seed_demo_data(self.store), len(DEMO_APPLICATIONS))
        self.assertEqual(seed_demo_data(self.store), 0)


if __name__ == "__main__":
    unittest.main()
