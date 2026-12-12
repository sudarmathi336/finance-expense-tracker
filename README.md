# Personal Expense Tracker

A practical desktop expense tracker built with Python, CustomTkinter, SQLite, Pandas, NumPy, and Matplotlib. Focused strictly on **recording and reviewing money you have already spent**.

## Features

- **Persistent SQLite Storage (`database.py`)**
  - Automatically creates `expenses.db` on startup.
  - Stores expense ID, amount, category, date spent, optional description, and optional payment method.
  - Validates inputs (positive amount, valid category, valid non-future `YYYY-MM-DD` date) and surfaces clear error messages.
- **Add Expense Form (`expense_views.py`)**
  - Defaults the date spent to today, with quick `Today` / `Yesterday` helpers or manual `YYYY-MM-DD` entry.
  - Validates required fields, confirms successful saves, and immediately updates the Dashboard and Expense History.
- **Expense History (`expense_views.py`)**
  - Lists saved expenses newest-first with date, category, description, payment method, and amount.
  - Live search plus category and date-period filters (`All Time`, `Today`, `Last 7 Days`, `Last 30 Days`, `This Month`, or any saved `YYYY-MM` month).
  - Edit saved expenses in a modal dialog or delete with confirmation.
- **Dashboard & Category Analytics (`categories.py`)**
  - Dark-themed KPI cards (Total Spent, Highest-Spending Category, Expense Records, Active Categories), donut chart, bar chart, and category breakdown across the 9 standardized categories.
  - Clearly displays the active reporting period and helpful empty states when no records match.
- **CSV Export**
  - Export currently filtered expenses (from Expense History) or the active reporting period's expenses (from Dashboard) to CSV with Date Spent, Amount, Category, Description, and Payment Method.
- **Standalone Demo Preview (`categories.py`)**
  - Running `categories.py` directly opens a clearly labeled **Demo Preview** using hardcoded sample data only, completely separate from your real SQLite records and with CSV export disabled.

## Project Structure

```text
finance-expense-tracker/
├── main.py                        # Main desktop app window & sidebar navigation
├── database.py                    # SQLite persistence, validation, and CSV export
├── expense_views.py               # Add Expense form, Edit dialog, and Expense History
├── categories.py                  # Dashboard analytics, charts, and standalone demo preview
├── requirements.txt               # Python package dependencies
├── tests/
│   └── test_expense_tracker.py    # Unit tests for storage, validation, analytics, and CSV export
└── README.md
```

## Setup & Installation

1. **Create and activate a virtual environment** (recommended):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   *(On Windows, if `python` points to the Microsoft Store alias, use `py -m venv .venv` instead.)*

2. **Install dependencies:**

   ```powershell
   pip install -r requirements.txt
   ```

## Running the App

- **Launch the full Expense Tracker (creates/uses `expenses.db`):**

  ```powershell
  python main.py
  ```

- **Launch the standalone Categories Demo Preview (sample data only, nothing saved):**

  ```powershell
  python categories.py
  ```

## Running Tests

```powershell
python -m unittest discover -s tests -v
```
