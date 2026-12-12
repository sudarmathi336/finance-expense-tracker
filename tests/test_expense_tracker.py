"""
Unit tests for database storage, validation, category analytics, and CSV export.
"""

import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from categories import CATEGORY_ORDER, analyze_category_spending
from database import (
    CATEGORY_NAMES,
    DatabaseError,
    ExpenseDatabase,
    export_expenses_to_csv,
    resolve_period_bounds,
    validate_expense_data,
)


class ExpenseDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_expenses.db"
        self.db = ExpenseDatabase(db_path=self.db_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_database_file_created_automatically(self):
        self.assertTrue(self.db_path.exists())
        self.assertEqual(self.db.list_expenses(), [])
        self.assertEqual(self.db.get_available_months(), [])

    def test_add_update_delete_and_newest_first_ordering(self):
        today = date(2026, 12, 12)
        id_old = self.db.add_expense(
            amount=120.5,
            category="Transportation",
            date_spent="2026-12-01",
            description="Metro pass",
            payment_method="UPI",
            reference_today=today,
        )
        id_new = self.db.add_expense(
            amount="450.25",
            category="Food & Groceries",
            date_spent="2026-12-10",
            description="Fresh produce",
            payment_method="Cash",
            reference_today=today,
        )
        id_same_day_newer = self.db.add_expense(
            amount=80,
            category="Food & Groceries",
            date_spent="2026-12-10",
            description="Coffee",
            payment_method="",
            reference_today=today,
        )

        rows = self.db.list_expenses(reference_today=today)
        self.assertEqual([r["id"] for r in rows], [id_same_day_newer, id_new, id_old])
        self.assertEqual(self.db.get_available_months(), ["2026-12"])

        self.db.update_expense(
            expense_id=id_old,
            amount=150.0,
            category="Bills & Utilities",
            date_spent="2026-12-05",
            description="Internet bill",
            payment_method="Debit Card",
            reference_today=today,
        )
        updated = self.db.get_expense(id_old)
        self.assertEqual(updated["amount"], 150.0)
        self.assertEqual(updated["category"], "Bills & Utilities")
        self.assertEqual(updated["date_spent"], "2026-12-05")
        self.assertEqual(updated["description"], "Internet bill")
        self.assertEqual(updated["payment_method"], "Debit Card")

        self.db.delete_expense(id_new)
        self.assertIsNone(self.db.get_expense(id_new))
        self.assertEqual(self.db.get_summary()["record_count"], 2)

    def test_search_category_and_period_filters(self):
        today = date(2026, 12, 12)
        self.db.add_expense(200, "Food & Groceries", "2026-12-12", "Lunch", "UPI", today)
        self.db.add_expense(500, "Shopping", "2026-12-08", "Shoes", "Credit Card", today)
        self.db.add_expense(900, "Healthcare", "2026-11-20", "Clinic visit", "Cash", today)

        self.assertEqual(len(self.db.list_expenses(search="lunch", reference_today=today)), 1)
        self.assertEqual(len(self.db.list_expenses(search="credit", reference_today=today)), 1)
        self.assertEqual(len(self.db.list_expenses(category="Shopping", reference_today=today)), 1)
        self.assertEqual(len(self.db.list_expenses(period="Today", reference_today=today)), 1)
        self.assertEqual(len(self.db.list_expenses(period="Last 7 Days", reference_today=today)), 2)
        self.assertEqual(len(self.db.list_expenses(period="2026-11", reference_today=today)), 1)
        self.assertEqual(self.db.get_available_months(), ["2026-12", "2026-11"])

    def test_validation_rejects_invalid_and_future_inputs(self):
        today = date(2026, 12, 12)
        tomorrow = (today + timedelta(days=1)).isoformat()

        for bad_amount in ("", "0", "-10", "abc", "nan", "inf"):
            with self.assertRaises(DatabaseError):
                validate_expense_data(bad_amount, CATEGORY_NAMES[0], "2026-12-12", reference_today=today)

        with self.assertRaises(DatabaseError):
            validate_expense_data(100, "Nonexistent Category", "2026-12-12", reference_today=today)

        with self.assertRaises(DatabaseError):
            validate_expense_data(100, CATEGORY_NAMES[0], "12-12-2026", reference_today=today)

        with self.assertRaises(DatabaseError):
            validate_expense_data(100, CATEGORY_NAMES[0], tomorrow, reference_today=today)

    def test_missing_record_raises_database_error(self):
        with self.assertRaises(DatabaseError):
            self.db.update_expense(9999, 50, CATEGORY_NAMES[0], "2026-12-12")
        with self.assertRaises(DatabaseError):
            self.db.delete_expense(9999)


class AnalyticsAndCsvTests(unittest.TestCase):
    def test_analyze_category_spending_and_unknown_category_fallback(self):
        today = date(2026, 12, 12)
        records = [
            {"id": 1, "date_spent": "2026-12-12", "amount": 300.0, "category": "Food & Groceries"},
            {"id": 2, "date_spent": "2026-12-10", "amount": 100.0, "category": "UnknownLegacyCat"},
            {"id": 3, "date_spent": "2026-11-15", "amount": 500.0, "category": "Shopping"},
        ]

        all_res = analyze_category_spending(records, selected_month="All Time", reference_today=today)
        self.assertEqual(all_res["record_count"], 3)
        self.assertAlmostEqual(all_res["total_expenses"], 900.0)
        self.assertAlmostEqual(all_res["category_totals"]["Other Expenses"], 100.0)
        self.assertEqual(all_res["highest_category"], "Shopping")

        dec_res = analyze_category_spending(records, selected_month="2026-12", reference_today=today)
        self.assertEqual(dec_res["record_count"], 2)
        self.assertAlmostEqual(dec_res["total_expenses"], 400.0)
        self.assertEqual(dec_res["highest_category"], "Food & Groceries")
        self.assertEqual(len(dec_res["category_totals"]), len(CATEGORY_ORDER))

        empty_res = analyze_category_spending([], selected_month="All Time", reference_today=today)
        self.assertEqual(empty_res["record_count"], 0)
        self.assertEqual(empty_res["total_expenses"], 0.0)
        self.assertEqual(empty_res["highest_category"], "—")

    def test_resolve_period_bounds(self):
        today = date(2026, 12, 12)
        start, end, label = resolve_period_bounds("2026-02", reference_today=today)
        self.assertEqual((start, end), ("2026-02-01", "2026-02-28"))
        self.assertIn("February 2026", label)

    def test_csv_export_writes_expected_columns_and_blocks_demo_or_empty(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "out.csv"
            rows = [
                {
                    "date_spent": "2026-12-12",
                    "amount": 250.5,
                    "category": "Food & Groceries",
                    "description": "Vegetables, fruits",
                    "payment_method": "UPI",
                }
            ]

            with self.assertRaises(DatabaseError):
                export_expenses_to_csv(rows, csv_path, is_demo=True)

            with self.assertRaises(DatabaseError):
                export_expenses_to_csv([], csv_path, is_demo=False)

            written = export_expenses_to_csv(rows, csv_path, is_demo=False)
            self.assertEqual(written, 1)

            with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
                parsed = list(csv.DictReader(handle))

            self.assertEqual(len(parsed), 1)
            self.assertEqual(
                parsed[0],
                {
                    "Date Spent": "2026-12-12",
                    "Amount": "250.50",
                    "Category": "Food & Groceries",
                    "Description": "Vegetables, fruits",
                    "Payment Method": "UPI",
                },
            )


if __name__ == "__main__":
    unittest.main()
