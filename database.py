"""
database.py - SQLite persistence and CSV export for recorded expenses.

Stores only expenses already spent (no income, budgets, or forecasts).
"""

import csv
import math
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

EXPENSE_CATEGORIES = [
    ("Food & Groceries", "#2ecc71", True),
    ("Shopping", "#e67e22", False),
    ("Transportation", "#3498db", True),
    ("Entertainment", "#9b59b6", False),
    ("Education", "#1abc9c", True),
    ("Healthcare", "#e74c3c", True),
    ("Bills & Utilities", "#f1c40f", True),
    ("Personal Expenses", "#e84393", False),
    ("Other Expenses", "#95a5a6", False),
]

CATEGORY_NAMES = [name for name, _, _ in EXPENSE_CATEGORIES]

DEFAULT_PAYMENT_METHODS = [
    "Cash",
    "UPI",
    "Debit Card",
    "Credit Card",
    "Bank Transfer",
    "Other",
]

DEFAULT_CURRENCY = "₹"
DEFAULT_DB_PATH = Path(__file__).resolve().parent / "expenses.db"


class DatabaseError(Exception):
    """Raised when reading, writing, or validating expense records fails."""


def validate_expense_data(
    amount,
    category,
    date_spent,
    description="",
    payment_method="",
    reference_today=None,
):
    """
    Validate and normalize an expense record before persistence.

    Returns a cleaned dictionary with amount, category, date_spent,
    description, and payment_method. Raises DatabaseError on invalid input.
    """
    if amount is None or str(amount).strip() == "":
        raise DatabaseError("Please enter an expense amount.")

    try:
        numeric_amount = float(str(amount).strip().replace(",", ""))
    except (TypeError, ValueError) as exc:
        raise DatabaseError("Amount must be a valid number (for example, 250 or 250.50).") from exc

    if not math.isfinite(numeric_amount) or numeric_amount <= 0:
        raise DatabaseError("Amount must be greater than zero.")

    cleaned_amount = round(numeric_amount, 2)
    if cleaned_amount <= 0:
        raise DatabaseError("Amount must be at least 0.01.")

    cleaned_category = str(category or "").strip()
    if cleaned_category not in CATEGORY_NAMES:
        raise DatabaseError("Please select a valid expense category.")

    raw_date = str(date_spent or "").strip()
    if not raw_date:
        raise DatabaseError("Please enter the date the expense was made (YYYY-MM-DD).")

    try:
        parsed_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise DatabaseError("Date must use YYYY-MM-DD format (for example, 2026-12-12).") from exc

    today = reference_today or date.today()
    if parsed_date > today:
        raise DatabaseError(
            "Future dates are not allowed. Only money already spent can be recorded."
        )

    cleaned_description = str(description or "").strip()
    cleaned_payment = str(payment_method or "").strip()

    return {
        "amount": cleaned_amount,
        "category": cleaned_category,
        "date_spent": parsed_date.isoformat(),
        "description": cleaned_description,
        "payment_method": cleaned_payment,
    }


def resolve_period_bounds(period, reference_today=None):
    """
    Convert a reporting period label into SQL-ready (start_date, end_date, label) bounds.

    Returns (start_iso_or_none, end_iso_or_none, human_readable_label).
    """
    today = reference_today or date.today()
    selected = str(period or "All Time").strip()

    if selected in ("", "All Time", "All Months"):
        return None, None, "All Time"
    if selected == "Today":
        day_str = today.isoformat()
        return day_str, day_str, f"Today ({day_str})"
    if selected == "Last 7 Days":
        start = (today - timedelta(days=6)).isoformat()
        end = today.isoformat()
        return start, end, f"Last 7 Days ({start} to {end})"
    if selected == "Last 30 Days":
        start = (today - timedelta(days=29)).isoformat()
        end = today.isoformat()
        return start, end, f"Last 30 Days ({start} to {end})"
    if selected == "This Month":
        start = today.replace(day=1).isoformat()
        end = today.isoformat()
        return start, end, f"This Month ({today.strftime('%Y-%m')})"

    try:
        month_start = datetime.strptime(selected, "%Y-%m").date().replace(day=1)
    except ValueError:
        return None, None, "All Time"

    if month_start.month == 12:
        next_month = month_start.replace(year=month_start.year + 1, month=1)
    else:
        next_month = month_start.replace(month=month_start.month + 1)
    month_end = next_month - timedelta(days=1)
    return (
        month_start.isoformat(),
        month_end.isoformat(),
        f"{month_start.strftime('%B %Y')} ({selected})",
    )


def export_expenses_to_csv(expenses, file_path, is_demo=False):
    """
    Export real saved expense records to a CSV file.

    Refuses to export demo data or empty record lists.
    Returns the number of exported rows.
    """
    if is_demo:
        raise DatabaseError("Demo data cannot be exported as real expense records.")

    rows = list(expenses or [])
    if not rows:
        raise DatabaseError("There are no matching expense records to export.")

    target = Path(file_path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "Date Spent",
                    "Amount",
                    "Category",
                    "Description",
                    "Payment Method",
                ],
            )
            writer.writeheader()
            for item in rows:
                writer.writerow(
                    {
                        "Date Spent": item.get("date_spent") or item.get("date", ""),
                        "Amount": f"{float(item.get('amount', 0.0)):.2f}",
                        "Category": item.get("category", ""),
                        "Description": item.get("description", ""),
                        "Payment Method": item.get("payment_method", ""),
                    }
                )
    except OSError as exc:
        raise DatabaseError(f"Could not write CSV file '{target.name}': {exc}") from exc

    return len(rows)


class ExpenseDatabase:
    """SQLite storage manager for personal expense records."""

    def __init__(self, db_path=DEFAULT_DB_PATH, currency=DEFAULT_CURRENCY):
        self.db_path = Path(db_path)
        self.currency = currency
        self.initialize()

    @contextmanager
    def _connect(self):
        conn = None
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
        except (OSError, sqlite3.Error) as exc:
            if conn is not None:
                conn.close()
            raise DatabaseError(f"Could not open expense database: {exc}") from exc

        try:
            yield conn
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self):
        """Create the expenses table and indexes if they do not already exist."""
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS expenses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        amount REAL NOT NULL CHECK (amount > 0),
                        category TEXT NOT NULL,
                        date_spent TEXT NOT NULL,
                        description TEXT NOT NULL DEFAULT '',
                        payment_method TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL DEFAULT (datetime('now')),
                        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_expenses_date
                    ON expenses(date_spent DESC, id DESC)
                    """
                )
                conn.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_expenses_category
                    ON expenses(category)
                    """
                )
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to initialize expense database: {exc}") from exc

    def get_currency(self):
        """Return the display currency symbol."""
        return self.currency

    def add_expense(
        self,
        amount,
        category,
        date_spent,
        description="",
        payment_method="",
        reference_today=None,
    ):
        """Validate and insert a new expense record. Returns the created row ID."""
        cleaned = validate_expense_data(
            amount=amount,
            category=category,
            date_spent=date_spent,
            description=description,
            payment_method=payment_method,
            reference_today=reference_today,
        )
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO expenses (amount, category, date_spent, description, payment_method)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        cleaned["amount"],
                        cleaned["category"],
                        cleaned["date_spent"],
                        cleaned["description"],
                        cleaned["payment_method"],
                    ),
                )
                return int(cursor.lastrowid)
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not save expense: {exc}") from exc

    def update_expense(
        self,
        expense_id,
        amount,
        category,
        date_spent,
        description="",
        payment_method="",
        reference_today=None,
    ):
        """Validate and update an existing expense record."""
        cleaned = validate_expense_data(
            amount=amount,
            category=category,
            date_spent=date_spent,
            description=description,
            payment_method=payment_method,
            reference_today=reference_today,
        )
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    """
                    UPDATE expenses
                    SET amount = ?,
                        category = ?,
                        date_spent = ?,
                        description = ?,
                        payment_method = ?,
                        updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (
                        cleaned["amount"],
                        cleaned["category"],
                        cleaned["date_spent"],
                        cleaned["description"],
                        cleaned["payment_method"],
                        int(expense_id),
                    ),
                )
                if cursor.rowcount == 0:
                    raise DatabaseError("The selected expense record no longer exists.")
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not update expense: {exc}") from exc

    def delete_expense(self, expense_id):
        """Delete an expense record by ID."""
        try:
            with self._connect() as conn:
                cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (int(expense_id),))
                if cursor.rowcount == 0:
                    raise DatabaseError("The selected expense record was already deleted.")
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not delete expense: {exc}") from exc

    def get_expense(self, expense_id):
        """Fetch a single expense record by ID, or None if not found."""
        try:
            with self._connect() as conn:
                row = conn.execute(
                    """
                    SELECT id, amount, category, date_spent, description, payment_method
                    FROM expenses
                    WHERE id = ?
                    """,
                    (int(expense_id),),
                ).fetchone()
                return dict(row) if row is not None else None
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not load expense details: {exc}") from exc

    def list_expenses(
        self,
        search="",
        category="All Categories",
        period="All Time",
        reference_today=None,
    ):
        """
        Return saved expenses sorted newest-first, filtered by search, category, and period.
        """
        clauses = []
        params = []

        selected_cat = str(category or "").strip()
        if selected_cat and selected_cat not in ("All Categories", "All"):
            clauses.append("category = ?")
            params.append(selected_cat)

        start_date, end_date, _ = resolve_period_bounds(period, reference_today=reference_today)
        if start_date:
            clauses.append("date_spent >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("date_spent <= ?")
            params.append(end_date)

        query_text = str(search or "").strip().lower()
        if query_text:
            like_pattern = f"%{query_text}%"
            clauses.append(
                "(LOWER(description) LIKE ? OR LOWER(category) LIKE ? "
                "OR LOWER(payment_method) LIKE ? OR date_spent LIKE ?)"
            )
            params.extend([like_pattern, like_pattern, like_pattern, like_pattern])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT id, amount, category, date_spent, description, payment_method
            FROM expenses
            {where_sql}
            ORDER BY date_spent DESC, id DESC
        """
        try:
            with self._connect() as conn:
                rows = conn.execute(sql, params).fetchall()
                return [dict(row) for row in rows]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not load saved expenses: {exc}") from exc

    def get_available_months(self):
        """Return distinct YYYY-MM months from saved expenses, newest first."""
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT DISTINCT substr(date_spent, 1, 7) AS month
                    FROM expenses
                    WHERE length(date_spent) >= 7
                    ORDER BY month DESC
                    """
                ).fetchall()
                return [row["month"] for row in rows if row["month"]]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not load expense months: {exc}") from exc

    def get_summary(self):
        """Return overall saved record count and total amount spent."""
        try:
            with self._connect() as conn:
                row = conn.execute(
                    """
                    SELECT COUNT(*) AS record_count, COALESCE(SUM(amount), 0.0) AS total_spent
                    FROM expenses
                    """
                ).fetchone()
                return {
                    "record_count": int(row["record_count"]),
                    "total_spent": float(row["total_spent"]),
                }
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not load expense summary: {exc}") from exc
