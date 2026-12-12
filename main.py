"""
main.py - Desktop application entry point for the Personal Expense Tracker.

Focused exclusively on recording and reviewing money already spent.
"""

import sys
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from categories import CategoriesFrame
from database import DatabaseError, ExpenseDatabase
from expense_views import AddExpenseFrame, ExpenseHistoryFrame


class ExpenseTrackerApp(ctk.CTk):
    """Main desktop application window with sidebar navigation."""

    def __init__(self, db):
        super().__init__()
        self.db = db

        self.title("Personal Expense Tracker")
        self.geometry("1240x800")
        self.minsize(980, 660)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.nav_buttons = {}
        self.views = {}
        self.active_view_name = None

        self._build_sidebar()
        self._build_views()
        self.show_view("dashboard")
        self._refresh_sidebar_summary()

    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self, width=230, corner_radius=0, fg_color="#111827")
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=18, pady=(22, 18))
        ctk.CTkLabel(
            brand,
            text="Expense Tracker",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand,
            text="Record & review money spent",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", pady=(2, 0))

        nav_items = [
            ("dashboard", "📊  Dashboard"),
            ("add", "➕  Add Expense"),
            ("history", "🧾  Expense History"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                sidebar,
                text=label,
                height=42,
                anchor="w",
                corner_radius=8,
                font=ctk.CTkFont(size=14, weight="bold"),
                fg_color="transparent",
                hover_color="#1f2937",
                text_color="#cbd5e1",
                command=lambda target=key: self.show_view(target),
            )
            btn.pack(fill="x", padx=14, pady=4)
            self.nav_buttons[key] = btn

        # Bottom summary card inside sidebar
        summary_card = ctk.CTkFrame(sidebar, corner_radius=10, fg_color="#1f2937")
        summary_card.pack(side="bottom", fill="x", padx=14, pady=18)

        ctk.CTkLabel(
            summary_card,
            text="Saved Spending Summary",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(10, 4))

        self.sidebar_total_label = ctk.CTkLabel(
            summary_card,
            text="₹0.00",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#f8fafc",
        )
        self.sidebar_total_label.pack(anchor="w", padx=12)

        self.sidebar_count_label = ctk.CTkLabel(
            summary_card,
            text="0 saved record(s)",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
        )
        self.sidebar_count_label.pack(anchor="w", padx=12, pady=(2, 10))

    def _build_views(self):
        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.grid(row=0, column=1, sticky="nsew")
        self.content_area.grid_columnconfigure(0, weight=1)
        self.content_area.grid_rowconfigure(0, weight=1)

        self.views["dashboard"] = CategoriesFrame(
            self.content_area,
            self.db,
            on_add_expense=lambda: self.show_view("add"),
            is_demo=False,
        )
        self.views["add"] = AddExpenseFrame(
            self.content_area,
            self.db,
            on_data_changed=self.refresh_all,
        )
        self.views["history"] = ExpenseHistoryFrame(
            self.content_area,
            self.db,
            on_data_changed=self.refresh_all,
            on_add_expense=lambda: self.show_view("add"),
        )

    def show_view(self, view_name):
        """Switch the active main panel and highlight the active sidebar button."""
        if view_name not in self.views:
            return

        if self.active_view_name and self.active_view_name in self.views:
            self.views[self.active_view_name].grid_forget()

        self.views[view_name].grid(row=0, column=0, sticky="nsew")
        self.active_view_name = view_name

        for key, btn in self.nav_buttons.items():
            if key == view_name:
                btn.configure(fg_color="#2563eb", text_color="#ffffff")
            else:
                btn.configure(fg_color="transparent", text_color="#cbd5e1")

        if view_name == "dashboard":
            self.views["dashboard"].refresh()
        elif view_name == "history":
            self.views["history"].refresh()

    def refresh_all(self):
        """Refresh dashboard, expense history, and sidebar summary after data changes."""
        self.views["dashboard"].refresh()
        self.views["history"].refresh()
        self._refresh_sidebar_summary()

    def _refresh_sidebar_summary(self):
        try:
            summary = self.db.get_summary()
            currency = self.db.get_currency()
            self.sidebar_total_label.configure(
                text=f"{currency}{summary['total_spent']:,.2f}"
            )
            self.sidebar_count_label.configure(
                text=f"{summary['record_count']} saved record(s)"
            )
        except DatabaseError as exc:
            self.sidebar_total_label.configure(text="DB Error")
            self.sidebar_count_label.configure(text=str(exc))


def main():
    """Initialize SQLite storage and launch the Expense Tracker desktop app."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    try:
        db = ExpenseDatabase()
    except DatabaseError as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Database Initialization Error", str(exc))
        root.destroy()
        sys.exit(1)

    app = ExpenseTrackerApp(db)
    app.mainloop()


if __name__ == "__main__":
    main()
