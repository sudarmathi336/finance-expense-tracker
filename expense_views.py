"""
expense_views.py - UI views for adding, editing, filtering, deleting, and exporting expenses.
"""

from datetime import date, timedelta
from tkinter import filedialog, messagebox
import customtkinter as ctk

from categories import CATEGORY_COLORS, CATEGORY_ICONS
from database import (
    CATEGORY_NAMES,
    DEFAULT_PAYMENT_METHODS,
    DatabaseError,
    export_expenses_to_csv,
    resolve_period_bounds,
    validate_expense_data,
)

BASE_PERIOD_OPTIONS = [
    "All Time",
    "Today",
    "Last 7 Days",
    "Last 30 Days",
    "This Month",
]


class ExpenseFormPanel(ctk.CTkFrame):
    """Reusable validated form for entering or editing a single expense."""

    def __init__(self, master, currency="₹", initial_data=None):
        super().__init__(master, fg_color="transparent")
        self.currency = currency

        self.amount_var = ctk.StringVar()
        self.category_var = ctk.StringVar(value=CATEGORY_NAMES[0])
        self.date_var = ctk.StringVar(value=date.today().isoformat())
        self.payment_var = ctk.StringVar(value="")
        self.description_var = ctk.StringVar()

        self._build_fields()
        if initial_data:
            self.set_values(initial_data)

    def _build_fields(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Row 0: Amount & Category
        amount_box = ctk.CTkFrame(self, fg_color="transparent")
        amount_box.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 12))
        ctk.CTkLabel(
            amount_box,
            text=f"Amount ({self.currency}) *",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", pady=(0, 4))
        self.amount_entry = ctk.CTkEntry(
            amount_box,
            textvariable=self.amount_var,
            placeholder_text="e.g. 250.00",
            height=38,
        )
        self.amount_entry.pack(fill="x")

        cat_box = ctk.CTkFrame(self, fg_color="transparent")
        cat_box.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=(0, 12))
        ctk.CTkLabel(
            cat_box,
            text="Category *",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", pady=(0, 4))
        self.category_menu = ctk.CTkOptionMenu(
            cat_box,
            variable=self.category_var,
            values=CATEGORY_NAMES,
            height=38,
        )
        self.category_menu.pack(fill="x")

        # Row 1: Date Spent & Payment Method
        date_box = ctk.CTkFrame(self, fg_color="transparent")
        date_box.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(0, 12))
        ctk.CTkLabel(
            date_box,
            text="Date Spent (YYYY-MM-DD) *",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", pady=(0, 4))

        date_row = ctk.CTkFrame(date_box, fg_color="transparent")
        date_row.pack(fill="x")
        self.date_entry = ctk.CTkEntry(
            date_row,
            textvariable=self.date_var,
            placeholder_text="YYYY-MM-DD",
            height=38,
        )
        self.date_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(
            date_row,
            text="Today",
            width=64,
            height=38,
            fg_color="#334155",
            hover_color="#475569",
            command=lambda: self.date_var.set(date.today().isoformat()),
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            date_row,
            text="Yesterday",
            width=78,
            height=38,
            fg_color="#334155",
            hover_color="#475569",
            command=lambda: self.date_var.set((date.today() - timedelta(days=1)).isoformat()),
        ).pack(side="left")

        pay_box = ctk.CTkFrame(self, fg_color="transparent")
        pay_box.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(0, 12))
        ctk.CTkLabel(
            pay_box,
            text="Payment Method (Optional)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", pady=(0, 4))
        self.payment_combo = ctk.CTkComboBox(
            pay_box,
            variable=self.payment_var,
            values=[""] + DEFAULT_PAYMENT_METHODS,
            height=38,
        )
        self.payment_combo.pack(fill="x")

        # Row 2: Description
        desc_box = ctk.CTkFrame(self, fg_color="transparent")
        desc_box.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ctk.CTkLabel(
            desc_box,
            text="Description (Optional)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", pady=(0, 4))
        self.description_entry = ctk.CTkEntry(
            desc_box,
            textvariable=self.description_var,
            placeholder_text="e.g. Weekly vegetables, metro recharge, electricity bill",
            height=38,
        )
        self.description_entry.pack(fill="x")

    def set_values(self, data):
        """Populate form fields from an existing expense dictionary."""
        amount = data.get("amount", "")
        self.amount_var.set(f"{float(amount):.2f}" if amount != "" else "")
        category = data.get("category", CATEGORY_NAMES[0])
        self.category_var.set(category if category in CATEGORY_NAMES else CATEGORY_NAMES[0])
        self.date_var.set(data.get("date_spent") or date.today().isoformat())
        self.payment_var.set(data.get("payment_method", "") or "")
        self.description_var.set(data.get("description", "") or "")

    def reset(self):
        """Clear entry values and default date back to today."""
        self.amount_var.set("")
        self.category_var.set(CATEGORY_NAMES[0])
        self.date_var.set(date.today().isoformat())
        self.payment_var.set("")
        self.description_var.set("")

    def get_validated_data(self):
        """Validate all inputs and return normalized values or raise DatabaseError."""
        return validate_expense_data(
            amount=self.amount_var.get(),
            category=self.category_var.get(),
            date_spent=self.date_var.get(),
            description=self.description_var.get(),
            payment_method=self.payment_var.get(),
        )


class AddExpenseFrame(ctk.CTkScrollableFrame):
    """Screen for recording a new expense already spent."""

    def __init__(self, master, db, on_data_changed=None):
        super().__init__(master, fg_color="transparent")
        self.db = db
        self.on_data_changed = on_data_changed
        self._build_ui()

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(18, 8))

        ctk.CTkLabel(
            header,
            text="Add Expense",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Record money you have already spent. Required fields are marked with *.",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        card = ctk.CTkFrame(self, corner_radius=12, fg_color="#1f2430")
        card.pack(fill="x", padx=24, pady=10)

        self.form = ExpenseFormPanel(card, currency=self.db.get_currency())
        self.form.pack(fill="x", padx=22, pady=(20, 10))

        self.feedback_label = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
            justify="left",
            wraplength=760,
        )
        self.feedback_label.pack(fill="x", padx=22, pady=(4, 10))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=22, pady=(0, 20))

        ctk.CTkButton(
            btn_row,
            text="Save Expense",
            height=40,
            width=150,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#2ecc71",
            hover_color="#27ae60",
            text_color="#0f172a",
            command=self._handle_save,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Clear Form",
            height=40,
            width=120,
            fg_color="#334155",
            hover_color="#475569",
            command=self._handle_clear,
        ).pack(side="left")

        tip_card = ctk.CTkFrame(self, corner_radius=12)
        tip_card.pack(fill="x", padx=24, pady=(4, 18))
        ctk.CTkLabel(
            tip_card,
            text=(
                "Tip: Date defaults to today, or you can enter/select any past date (YYYY-MM-DD). "
                "Future dates are blocked because this tracker only records money already spent."
            ),
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
            anchor="w",
            justify="left",
            wraplength=780,
        ).pack(fill="x", padx=16, pady=12)

    def _show_feedback(self, message, is_error=False):
        color = "#f87171" if is_error else "#4ade80"
        self.feedback_label.configure(text=message, text_color=color)

    def _handle_clear(self):
        self.form.reset()
        self.feedback_label.configure(text="")

    def _handle_save(self):
        try:
            cleaned = self.form.get_validated_data()
            self.db.add_expense(
                amount=cleaned["amount"],
                category=cleaned["category"],
                date_spent=cleaned["date_spent"],
                description=cleaned["description"],
                payment_method=cleaned["payment_method"],
            )
        except DatabaseError as exc:
            self._show_feedback(str(exc), is_error=True)
            return

        currency = self.db.get_currency()
        self._show_feedback(
            f"Saved {currency}{cleaned['amount']:,.2f} under {cleaned['category']} "
            f"({cleaned['date_spent']}).",
            is_error=False,
        )
        self.form.reset()
        if self.on_data_changed:
            self.on_data_changed()


class EditExpenseDialog(ctk.CTkToplevel):
    """Modal dialog for editing an existing saved expense."""

    def __init__(self, master, db, expense_data, on_saved=None):
        super().__init__(master)
        self.db = db
        self.expense_id = expense_data["id"]
        self.on_saved = on_saved

        self.title("Edit Expense")
        self.geometry("680x430")
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self.grab_set()

        container = ctk.CTkFrame(self, fg_color="#1f2430", corner_radius=12)
        container.pack(fill="both", expand=True, padx=16, pady=16)

        ctk.CTkLabel(
            container,
            text=f"Edit Expense #{self.expense_id}",
            font=ctk.CTkFont(size=18, weight="bold"),
        ).pack(anchor="w", padx=18, pady=(16, 8))

        self.form = ExpenseFormPanel(
            container,
            currency=self.db.get_currency(),
            initial_data=expense_data,
        )
        self.form.pack(fill="x", padx=18, pady=(4, 6))

        self.error_label = ctk.CTkLabel(
            container,
            text="",
            text_color="#f87171",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
            wraplength=600,
        )
        self.error_label.pack(fill="x", padx=18, pady=(2, 10))

        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x", padx=18, pady=(0, 16))

        ctk.CTkButton(
            btn_row,
            text="Save Changes",
            height=38,
            width=140,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#3498db",
            hover_color="#2980b9",
            command=self._save_changes,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            height=38,
            width=100,
            fg_color="#334155",
            hover_color="#475569",
            command=self.destroy,
        ).pack(side="left")

    def _save_changes(self):
        try:
            cleaned = self.form.get_validated_data()
            self.db.update_expense(
                expense_id=self.expense_id,
                amount=cleaned["amount"],
                category=cleaned["category"],
                date_spent=cleaned["date_spent"],
                description=cleaned["description"],
                payment_method=cleaned["payment_method"],
            )
        except DatabaseError as exc:
            self.error_label.configure(text=str(exc))
            return

        if self.on_saved:
            self.on_saved()
        self.destroy()


class ExpenseHistoryFrame(ctk.CTkFrame):
    """Searchable, filterable expense history with edit, delete, and CSV export."""

    def __init__(self, master, db, on_data_changed=None, on_add_expense=None):
        super().__init__(master, fg_color="transparent")
        self.db = db
        self.on_data_changed = on_data_changed
        self.on_add_expense = on_add_expense

        self.search_var = ctk.StringVar()
        self.category_var = ctk.StringVar(value="All Categories")
        self.period_var = ctk.StringVar(value="All Time")
        self.current_rows = []
        self._search_after_id = None

        self._build_ui()
        self.refresh()

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(16, 8))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_col,
            text="Expense History",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Review, search, edit, delete, or export your saved expenses (newest first)",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        ctk.CTkButton(
            header,
            text="Export Filtered CSV",
            height=36,
            width=155,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#3498db",
            hover_color="#2980b9",
            command=self._export_csv,
        ).pack(side="right")

        # Filter bar
        filter_card = ctk.CTkFrame(self, corner_radius=12, fg_color="#1f2430")
        filter_card.pack(fill="x", padx=22, pady=(4, 8))

        filter_row = ctk.CTkFrame(filter_card, fg_color="transparent")
        filter_row.pack(fill="x", padx=14, pady=12)

        self.search_entry = ctk.CTkEntry(
            filter_row,
            textvariable=self.search_var,
            placeholder_text="Search description, category, payment method, or date...",
            height=36,
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.search_entry.bind("<KeyRelease>", self._on_search_key)

        self.category_menu = ctk.CTkOptionMenu(
            filter_row,
            variable=self.category_var,
            values=["All Categories"] + CATEGORY_NAMES,
            command=lambda _: self.refresh(),
            width=175,
            height=36,
        )
        self.category_menu.pack(side="left", padx=(0, 8))

        self.period_menu = ctk.CTkOptionMenu(
            filter_row,
            variable=self.period_var,
            values=BASE_PERIOD_OPTIONS,
            command=lambda _: self.refresh(),
            width=155,
            height=36,
        )
        self.period_menu.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            filter_row,
            text="Reset",
            width=76,
            height=36,
            fg_color="#334155",
            hover_color="#475569",
            command=self.reset_filters,
        ).pack(side="left")

        # Summary & status strip
        self.summary_label = ctk.CTkLabel(
            self,
            text="",
            text_color="#cbd5e1",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        )
        self.summary_label.pack(fill="x", padx=24, pady=(2, 4))

        self.status_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=12),
            anchor="w",
        )
        self.status_label.pack(fill="x", padx=24, pady=(0, 4))

        # Scrollable list of expense rows
        self.list_container = ctk.CTkScrollableFrame(
            self,
            corner_radius=12,
            fg_color="#1f2430",
        )
        self.list_container.pack(fill="both", expand=True, padx=22, pady=(2, 16))

    def _on_search_key(self, _event=None):
        if self._search_after_id is not None:
            self.after_cancel(self._search_after_id)
        self._search_after_id = self.after(180, self.refresh)

    def reset_filters(self):
        """Reset search, category, and period filters back to defaults."""
        self.search_var.set("")
        self.category_var.set("All Categories")
        self.period_var.set("All Time")
        self.status_label.configure(text="")
        self.refresh()

    def _set_status(self, message, is_error=False):
        color = "#f87171" if is_error else "#4ade80"
        self.status_label.configure(text=message, text_color=color)

    def refresh(self):
        """Reload matching expense rows from SQLite and render them."""
        try:
            months = self.db.get_available_months()
            period_options = BASE_PERIOD_OPTIONS + months
            self.period_menu.configure(values=period_options)
            if self.period_var.get() not in period_options:
                self.period_var.set("All Time")

            rows = self.db.list_expenses(
                search=self.search_var.get(),
                category=self.category_var.get(),
                period=self.period_var.get(),
            )
            total_summary = self.db.get_summary()
            currency = self.db.get_currency()
        except DatabaseError as exc:
            self.current_rows = []
            self._set_status(str(exc), is_error=True)
            self._render_empty_state(error_message=str(exc))
            return

        self.current_rows = rows
        filtered_total = sum(float(item["amount"]) for item in rows)
        _, _, period_label = resolve_period_bounds(self.period_var.get())
        self.summary_label.configure(
            text=(
                f"Showing {len(rows)} expense(s)  •  Filtered Total: {currency}{filtered_total:,.2f}  "
                f"•  Period: {period_label}"
            )
        )

        for widget in self.list_container.winfo_children():
            widget.destroy()

        if not rows:
            self._render_empty_state(has_any_records=total_summary["record_count"] > 0)
            return

        for expense in rows:
            self._render_expense_row(expense, currency)

    def _render_empty_state(self, has_any_records=False, error_message=None):
        for widget in self.list_container.winfo_children():
            widget.destroy()

        box = ctk.CTkFrame(self.list_container, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=24, pady=48)

        if error_message:
            title = "Unable to load expenses"
            subtitle = error_message
        elif has_any_records:
            title = "No matching expenses found"
            subtitle = "Try clearing your search text or changing the category/date period filter."
        else:
            title = "No expenses recorded yet"
            subtitle = "Add your first expense to start building your spending history."

        ctk.CTkLabel(
            box,
            text=title,
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(pady=(0, 6))
        ctk.CTkLabel(
            box,
            text=subtitle,
            text_color="#94a3b8",
            font=ctk.CTkFont(size=13),
            wraplength=540,
        ).pack(pady=(0, 14))

        if not error_message:
            if has_any_records:
                ctk.CTkButton(
                    box,
                    text="Reset Filters",
                    width=130,
                    fg_color="#334155",
                    hover_color="#475569",
                    command=self.reset_filters,
                ).pack()
            elif self.on_add_expense:
                ctk.CTkButton(
                    box,
                    text="Add an Expense",
                    width=150,
                    fg_color="#2ecc71",
                    hover_color="#27ae60",
                    text_color="#0f172a",
                    font=ctk.CTkFont(size=13, weight="bold"),
                    command=self.on_add_expense,
                ).pack()

    def _render_expense_row(self, expense, currency):
        row = ctk.CTkFrame(self.list_container, corner_radius=10, fg_color="#161b26")
        row.pack(fill="x", padx=8, pady=4)

        cat = expense["category"]
        color = CATEGORY_COLORS.get(cat, "#95a5a6")
        icon = CATEGORY_ICONS.get(cat, "•")
        description = expense["description"].strip() if expense.get("description") else ""
        payment = expense["payment_method"].strip() if expense.get("payment_method") else ""

        # Left column: Date + Category + Description + Payment Method
        left = ctk.CTkFrame(row, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=14, pady=10)

        meta_line = ctk.CTkFrame(left, fg_color="transparent")
        meta_line.pack(fill="x")

        ctk.CTkLabel(
            meta_line,
            text=expense["date_spent"],
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#cbd5e1",
        ).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            meta_line,
            text=f"{icon}  {cat}",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=color,
        ).pack(side="left", padx=(0, 10))

        if payment:
            ctk.CTkLabel(
                meta_line,
                text=f"via {payment}",
                font=ctk.CTkFont(size=11),
                text_color="#94a3b8",
            ).pack(side="left")

        ctk.CTkLabel(
            left,
            text=description if description else "No description",
            font=ctk.CTkFont(size=13),
            text_color="#f8fafc" if description else "#64748b",
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

        # Right column: Amount + Edit/Delete actions
        right = ctk.CTkFrame(row, fg_color="transparent")
        right.pack(side="right", padx=14, pady=10)

        ctk.CTkLabel(
            right,
            text=f"{currency}{float(expense['amount']):,.2f}",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#f8fafc",
        ).pack(side="left", padx=(0, 14))

        ctk.CTkButton(
            right,
            text="Edit",
            width=64,
            height=30,
            fg_color="#334155",
            hover_color="#475569",
            command=lambda item=expense: self._open_edit_dialog(item),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            right,
            text="Delete",
            width=70,
            height=30,
            fg_color="#7f1d1d",
            hover_color="#dc2626",
            command=lambda item=expense: self._confirm_delete(item),
        ).pack(side="left")

    def _open_edit_dialog(self, expense):
        EditExpenseDialog(
            self,
            self.db,
            expense_data=expense,
            on_saved=self._on_edit_saved,
        )

    def _on_edit_saved(self):
        self._set_status("Expense updated.", is_error=False)
        if self.on_data_changed:
            self.on_data_changed()
        else:
            self.refresh()

    def _confirm_delete(self, expense):
        currency = self.db.get_currency()
        desc_line = f"\nDescription: {expense['description']}" if expense.get("description") else ""
        confirmed = messagebox.askyesno(
            "Confirm Delete",
            (
                "Are you sure you want to delete this expense?\n\n"
                f"Date: {expense['date_spent']}\n"
                f"Category: {expense['category']}\n"
                f"Amount: {currency}{float(expense['amount']):,.2f}"
                f"{desc_line}"
            ),
            parent=self.winfo_toplevel(),
        )
        if not confirmed:
            return

        try:
            self.db.delete_expense(expense["id"])
        except DatabaseError as exc:
            self._set_status(str(exc), is_error=True)
            messagebox.showerror("Delete Failed", str(exc), parent=self.winfo_toplevel())
            return

        self._set_status("Expense deleted.", is_error=False)
        if self.on_data_changed:
            self.on_data_changed()
        else:
            self.refresh()

    def _export_csv(self):
        if not self.current_rows:
            messagebox.showinfo(
                "Nothing to Export",
                "There are no matching saved expenses to export.",
                parent=self.winfo_toplevel(),
            )
            return

        default_name = f"expenses_{date.today().isoformat()}.csv"
        file_path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title="Export Filtered Expenses to CSV",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not file_path:
            return

        try:
            count = export_expenses_to_csv(self.current_rows, file_path, is_demo=False)
        except DatabaseError as exc:
            self._set_status(str(exc), is_error=True)
            messagebox.showerror("Export Failed", str(exc), parent=self.winfo_toplevel())
            return

        self._set_status(f"Exported {count} expense record(s) to CSV.", is_error=False)
        messagebox.showinfo(
            "Export Complete",
            f"Exported {count} expense record(s) to:\n{file_path}",
            parent=self.winfo_toplevel(),
        )
