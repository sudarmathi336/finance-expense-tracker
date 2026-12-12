"""
categories.py - Expense Dashboard & Category Analytics (Pie & Bar Charts).

Handles the 9 standardized expense categories, computes category-wise metrics
with Pandas, and renders dark-themed Matplotlib pie and bar charts.
Run directly for a clearly labeled standalone demo preview using sample data.
"""

from datetime import date
from tkinter import filedialog, messagebox

import customtkinter as ctk
import numpy as np
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

try:
    from database import (
        EXPENSE_CATEGORIES,
        DatabaseError,
        export_expenses_to_csv,
        resolve_period_bounds,
    )
except ModuleNotFoundError as exc:
    if exc.name != "database":
        raise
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

    class DatabaseError(Exception):
        """Fallback error type when running standalone without database.py."""

    def resolve_period_bounds(period, reference_today=None):
        selected = str(period or "All Time").strip()
        if selected in ("", "All Time", "All Months"):
            return None, None, "All Time"
        return f"{selected}-01", f"{selected}-31", selected

    def export_expenses_to_csv(*_args, **_kwargs):
        raise DatabaseError("CSV export is unavailable in standalone preview mode.")


CATEGORY_ORDER = [name for name, _, _ in EXPENSE_CATEGORIES]
CATEGORY_COLORS = {name: color for name, color, _ in EXPENSE_CATEGORIES}

CATEGORY_ICONS = {
    "Food & Groceries": "🛒",
    "Shopping": "🛍️",
    "Transportation": "🚗",
    "Entertainment": "🎬",
    "Education": "📚",
    "Healthcare": "🏥",
    "Bills & Utilities": "💡",
    "Personal Expenses": "👤",
    "Other Expenses": "📦",
}

ESSENTIAL_CATEGORIES = {name for name, _, is_ess in EXPENSE_CATEGORIES if is_ess}

DASHBOARD_PERIOD_PRESETS = [
    "All Time",
    "Today",
    "Last 7 Days",
    "Last 30 Days",
    "This Month",
]


def _empty_analysis(period_label="All Time"):
    """Return a zeroed category analysis dictionary."""
    return {
        "category_totals": {cat: 0.0 for cat in CATEGORY_ORDER},
        "category_percentages": {cat: 0.0 for cat in CATEGORY_ORDER},
        "category_counts": {cat: 0 for cat in CATEGORY_ORDER},
        "total_expenses": 0.0,
        "record_count": 0,
        "highest_category": "—",
        "highest_amount": 0.0,
        "highest_pct": 0.0,
        "active_categories": 0,
        "period_label": period_label,
    }


def style_dark_chart(fig, ax, bg_color="#1f2430"):
    """Apply clean dark-mode styling to Matplotlib figures and axes."""
    fig.patch.set_facecolor(bg_color)
    ax.set_facecolor(bg_color)
    ax.tick_params(colors="#cbd5e1", labelsize=8.5)
    ax.xaxis.label.set_color("#cbd5e1")
    ax.yaxis.label.set_color("#cbd5e1")
    ax.title.set_color("#f8fafc")
    for spine in ax.spines.values():
        spine.set_color("#334155")


def analyze_category_spending(
    transactions,
    selected_month="All Time",
    reference_today=None,
):
    """
    Analyze saved expense records by category using Pandas.

    Accepts records with either ``date_spent`` or ``date`` columns, filters out
    non-expense rows (if ``type`` is present) and non-positive amounts, maps
    unknown categories to ``Other Expenses``, and filters by reporting period.
    """
    start_date, end_date, period_label = resolve_period_bounds(
        selected_month,
        reference_today=reference_today,
    )

    df = pd.DataFrame(transactions or [])
    if df.empty or "amount" not in df.columns or "category" not in df.columns:
        return _empty_analysis(period_label)

    date_col = "date_spent" if "date_spent" in df.columns else "date" if "date" in df.columns else None
    if date_col is None:
        return _empty_analysis(period_label)

    if "type" in df.columns:
        exp_df = df[df["type"].astype(str).str.lower() == "expense"].copy()
    else:
        exp_df = df.copy()

    if exp_df.empty:
        return _empty_analysis(period_label)

    exp_df["parsed_date"] = pd.to_datetime(exp_df[date_col], errors="coerce")
    exp_df["amount"] = pd.to_numeric(exp_df["amount"], errors="coerce")
    exp_df = exp_df.dropna(subset=["parsed_date", "amount"])
    exp_df = exp_df[exp_df["amount"] > 0]

    if exp_df.empty:
        return _empty_analysis(period_label)

    exp_df["iso_date"] = exp_df["parsed_date"].dt.strftime("%Y-%m-%d")
    if start_date:
        exp_df = exp_df[exp_df["iso_date"] >= start_date]
    if end_date:
        exp_df = exp_df[exp_df["iso_date"] <= end_date]

    if exp_df.empty:
        return _empty_analysis(period_label)

    valid_cats = set(CATEGORY_ORDER)
    exp_df["normalized_category"] = exp_df["category"].apply(
        lambda val: val if val in valid_cats else "Other Expenses"
    )

    grouped = exp_df.groupby("normalized_category")["amount"].agg(["sum", "count"])
    base_totals = {cat: 0.0 for cat in CATEGORY_ORDER}
    base_pcts = {cat: 0.0 for cat in CATEGORY_ORDER}
    base_counts = {cat: 0 for cat in CATEGORY_ORDER}

    for cat in CATEGORY_ORDER:
        if cat in grouped.index:
            base_totals[cat] = float(grouped.loc[cat, "sum"])
            base_counts[cat] = int(grouped.loc[cat, "count"])

    total_expenses = float(sum(base_totals.values()))
    record_count = int(len(exp_df))

    if total_expenses > 0:
        for cat in CATEGORY_ORDER:
            base_pcts[cat] = (base_totals[cat] / total_expenses) * 100.0
        highest_category = max(CATEGORY_ORDER, key=lambda c: base_totals[c])
        highest_amount = base_totals[highest_category]
        highest_pct = base_pcts[highest_category]
    else:
        highest_category = "—"
        highest_amount = 0.0
        highest_pct = 0.0

    active_categories = sum(1 for v in base_totals.values() if v > 0)

    return {
        "category_totals": base_totals,
        "category_percentages": base_pcts,
        "category_counts": base_counts,
        "total_expenses": total_expenses,
        "record_count": record_count,
        "highest_category": highest_category,
        "highest_amount": highest_amount,
        "highest_pct": highest_pct,
        "active_categories": active_categories,
        "period_label": period_label,
    }


def plot_category_pie(fig, ax, category_totals, currency="₹", title="Category Spending Share"):
    """Render a donut chart for non-zero expense categories."""
    ax.clear()
    style_dark_chart(fig, ax)

    non_zero = [(c, v) for c, v in category_totals.items() if v > 0]
    if not non_zero:
        fig.subplots_adjust(left=0.05, right=0.95, top=0.88, bottom=0.08)
        ax.text(
            0.5,
            0.5,
            "No matching expenses for this period",
            ha="center",
            va="center",
            color="#94a3b8",
            fontsize=11,
        )
        ax.set_title(title, fontsize=11, fontweight="bold", pad=10)
        ax.axis("off")
        return

    fig.subplots_adjust(left=0.02, right=0.56, top=0.86, bottom=0.06)
    non_zero.sort(key=lambda item: item[1], reverse=True)
    labels = [c for c, _ in non_zero]
    values = [v for _, v in non_zero]
    colors = [CATEGORY_COLORS.get(c, "#95a5a6") for c in labels]

    wedges, _, _ = ax.pie(
        values,
        labels=None,
        autopct=lambda pct: f"{pct:.1f}%" if pct >= 5 else "",
        startangle=140,
        colors=colors,
        pctdistance=0.76,
        wedgeprops={"width": 0.52, "edgecolor": "#1f2430", "linewidth": 1.5},
        textprops={"fontsize": 8.5, "color": "white", "weight": "bold"},
    )
    legend = ax.legend(
        wedges,
        [f"{c} ({currency}{v:,.0f})" for c, v in non_zero],
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        fontsize=8,
        frameon=False,
    )
    for text in legend.get_texts():
        text.set_color("#e2e8f0")
    ax.set_title(title, fontsize=11, fontweight="bold", pad=10)


def plot_category_bar(fig, ax, category_totals, currency="₹", title="Category-Wise Comparison"):
    """Render a vertical bar chart comparing category expenses."""
    ax.clear()
    style_dark_chart(fig, ax)

    non_zero = [(c, v) for c, v in category_totals.items() if v > 0]
    if not non_zero:
        ax.text(
            0.5,
            0.5,
            "No matching expenses for this period",
            ha="center",
            va="center",
            color="#94a3b8",
            fontsize=11,
        )
        ax.set_title(title, fontsize=11, fontweight="bold", pad=10)
        ax.axis("off")
        return

    non_zero.sort(key=lambda item: item[1], reverse=True)
    cats = [c for c, _ in non_zero]
    vals = [v for _, v in non_zero]
    colors = [CATEGORY_COLORS.get(c, "#3498db") for c in cats]

    x_pos = np.arange(len(cats))
    bars = ax.bar(x_pos, vals, color=colors, width=0.56, edgecolor="none")
    for bar, val in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{currency}{val:,.0f}",
            ha="center",
            va="bottom",
            fontsize=7.8,
            color="#e2e8f0",
        )

    ax.set_title(title, fontsize=11, fontweight="bold", pad=10)
    ax.set_ylabel(f"Amount ({currency})", fontsize=9)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(cats, rotation=28, ha="right", fontsize=8)
    ax.set_ylim(0, max(vals) * 1.2)
    ax.grid(axis="y", color="#334155", alpha=0.5, linestyle="--")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


class CategoriesFrame(ctk.CTkScrollableFrame):
    """Dashboard & category-wise spending breakdown with Pie and Bar charts."""

    def __init__(self, master, db, user_id=1, on_add_expense=None, is_demo=False):
        super().__init__(master, fg_color="transparent")
        self.db = db
        self.user_id = user_id
        self.on_add_expense = on_add_expense
        self.is_demo = is_demo
        self.selected_period = ctk.StringVar(value="All Time")
        self.filtered_expenses = []
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        if self.is_demo:
            demo_banner = ctk.CTkFrame(
                self,
                corner_radius=10,
                fg_color="#451a03",
                border_width=1,
                border_color="#f59e0b",
            )
            demo_banner.pack(fill="x", padx=22, pady=(14, 0))
            ctk.CTkLabel(
                demo_banner,
                text=(
                    "DEMO PREVIEW MODE — Showing hardcoded sample data only. "
                    "Records are not saved and CSV export is disabled. "
                    "Run main.py to track your real expenses."
                ),
                text_color="#fde68a",
                font=ctk.CTkFont(size=12, weight="bold"),
                wraplength=980,
                justify="left",
                anchor="w",
            ).pack(fill="x", padx=14, pady=10)

        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(16, 8))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_col,
            text="Expense Dashboard — Demo Preview" if self.is_demo else "Expense Dashboard",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(anchor="w")
        self.period_subtitle = ctk.CTkLabel(
            title_col,
            text="Reporting Period: All Time",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
        )
        self.period_subtitle.pack(anchor="w")

        filter_box = ctk.CTkFrame(header, fg_color="transparent")
        filter_box.pack(side="right")
        ctk.CTkLabel(filter_box, text="Reporting Period:", font=ctk.CTkFont(size=12)).pack(
            side="left", padx=(0, 6)
        )
        self.period_menu = ctk.CTkOptionMenu(
            filter_box,
            variable=self.selected_period,
            values=DASHBOARD_PERIOD_PRESETS,
            command=lambda _: self.refresh(),
            width=150,
        )
        self.period_menu.pack(side="left")

        if not self.is_demo:
            self.export_btn = ctk.CTkButton(
                filter_box,
                text="Export CSV",
                width=110,
                fg_color="#3498db",
                hover_color="#2980b9",
                font=ctk.CTkFont(size=12, weight="bold"),
                command=self._export_period_csv,
            )
            self.export_btn.pack(side="left", padx=(10, 0))

        # KPI Cards (4 metrics: Total Spent, Highest Category, Expense Records, Active Categories)
        kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        kpi_row.pack(fill="x", padx=22, pady=6)
        for col in range(4):
            kpi_row.grid_columnconfigure(col, weight=1, uniform="cat_kpis")

        self.card_total = self._make_kpi_card(kpi_row, 0, "Total Spent", "₹0.00", "#e74c3c")
        self.card_top = self._make_kpi_card(kpi_row, 1, "Highest-Spending Category", "—", "#f39c12")
        self.card_records = self._make_kpi_card(kpi_row, 2, "Expense Records", "0", "#2ecc71")
        self.card_active = self._make_kpi_card(kpi_row, 3, "Active Categories", "0 / 9", "#3498db")

        # Side-by-side Charts
        charts_row = ctk.CTkFrame(self, fg_color="transparent")
        charts_row.pack(fill="x", padx=22, pady=10)
        charts_row.grid_columnconfigure(0, weight=1)
        charts_row.grid_columnconfigure(1, weight=1)

        pie_card = ctk.CTkFrame(charts_row, corner_radius=12, fg_color="#1f2430")
        pie_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.pie_fig = Figure(figsize=(5.5, 3.6), dpi=96)
        self.pie_ax = self.pie_fig.add_subplot(111)
        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, master=pie_card)
        self.pie_canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        bar_card = ctk.CTkFrame(charts_row, corner_radius=12, fg_color="#1f2430")
        bar_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.bar_fig = Figure(figsize=(5.3, 3.6), dpi=96)
        self.bar_ax = self.bar_fig.add_subplot(111)
        self.bar_canvas = FigureCanvasTkAgg(self.bar_fig, master=bar_card)
        self.bar_canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        # Category Breakdown Table
        table_card = ctk.CTkFrame(self, corner_radius=12)
        table_card.pack(fill="x", padx=22, pady=(6, 18))

        ctk.CTkLabel(
            table_card,
            text="Category-Wise Spending Breakdown",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", padx=16, pady=(12, 8))

        self.breakdown_container = ctk.CTkFrame(table_card, fg_color="transparent")
        self.breakdown_container.pack(fill="x", padx=16, pady=(0, 14))

    def _make_kpi_card(self, parent, col, title, value, color):
        card = ctk.CTkFrame(parent, corner_radius=12)
        card.grid(row=0, column=col, sticky="nsew", padx=5)
        ctk.CTkLabel(
            card, text=title, text_color="#94a3b8", font=ctk.CTkFont(size=12)
        ).pack(anchor="w", padx=14, pady=(12, 2))
        lbl = ctk.CTkLabel(
            card, text=value, text_color=color, font=ctk.CTkFont(size=18, weight="bold")
        )
        lbl.pack(anchor="w", padx=14, pady=(0, 12))
        return lbl

    def _load_source_data(self):
        """Load currency, available months, and expenses from ExpenseDatabase or preview stub."""
        if hasattr(self.db, "get_currency"):
            currency = self.db.get_currency()
        else:
            currency = self.db.get_user(self.user_id).get("currency", "₹")

        if hasattr(self.db, "list_expenses"):
            months = self.db.get_available_months()
            rows = self.db.list_expenses(period="All Time")
        else:
            months = self.db.get_available_months(self.user_id)
            rows = self.db.get_transactions(self.user_id)

        return currency, months, rows

    def refresh(self):
        """Reload saved expenses and redraw KPIs, charts, and category breakdown."""
        try:
            currency, months, rows = self._load_source_data()
        except DatabaseError as exc:
            self.filtered_expenses = []
            self.period_subtitle.configure(
                text=f"Database error: {exc}",
                text_color="#f87171",
            )
            self._render_empty_breakdown(
                title="Could not load expense records",
                subtitle=str(exc),
                show_reset=False,
            )
            return

        period_options = (
            (["All Time"] + months) if self.is_demo else (DASHBOARD_PERIOD_PRESETS + months)
        )
        self.period_menu.configure(values=period_options)
        if self.selected_period.get() not in period_options:
            self.selected_period.set("All Time")

        active_period = self.selected_period.get()
        start_date, end_date, period_label = resolve_period_bounds(active_period)
        self.filtered_expenses = self._filter_rows_for_period(rows, start_date, end_date)

        analysis = analyze_category_spending(rows, selected_month=active_period)
        record_count = analysis["record_count"]

        prefix = "Demo Sample Data  •  " if self.is_demo else ""
        self.period_subtitle.configure(
            text=f"{prefix}Reporting Period: {period_label}  •  {record_count} expense record(s)",
            text_color="#94a3b8",
        )

        self.card_total.configure(text=f"{currency}{analysis['total_expenses']:,.2f}")
        if analysis["highest_category"] == "—":
            self.card_top.configure(text="No Expenses")
        else:
            self.card_top.configure(
                text=f"{analysis['highest_category']} ({analysis['highest_pct']:.1f}%)"
            )
        self.card_records.configure(text=str(record_count))
        self.card_active.configure(text=f"{analysis['active_categories']} / {len(CATEGORY_ORDER)}")

        plot_category_pie(
            self.pie_fig,
            self.pie_ax,
            analysis["category_totals"],
            currency=currency,
            title=f"Spending Distribution ({period_label})",
        )
        self.pie_canvas.draw()

        plot_category_bar(
            self.bar_fig,
            self.bar_ax,
            analysis["category_totals"],
            currency=currency,
            title=f"Category Totals ({period_label})",
        )
        self.bar_fig.tight_layout()
        self.bar_canvas.draw()

        for widget in self.breakdown_container.winfo_children():
            widget.destroy()

        if record_count == 0:
            self._render_empty_breakdown(
                title=f"No matching expenses for {period_label}",
                subtitle=(
                    "Record an expense from the Add Expense tab or switch to another reporting period."
                ),
                show_reset=(active_period != "All Time"),
            )
            return

        totals = analysis["category_totals"]
        pcts = analysis["category_percentages"]
        counts = analysis["category_counts"]

        sorted_cats = sorted(CATEGORY_ORDER, key=lambda c: totals[c], reverse=True)
        for cat in sorted_cats:
            amt = totals[cat]
            pct = pcts[cat]
            cnt = counts[cat]
            color = CATEGORY_COLORS.get(cat, "#3498db")
            icon = CATEGORY_ICONS.get(cat, "•")
            tag = "Essential" if cat in ESSENTIAL_CATEGORIES else "Discretionary"

            row_frame = ctk.CTkFrame(self.breakdown_container, corner_radius=8)
            row_frame.pack(fill="x", pady=4)

            left = ctk.CTkFrame(row_frame, fg_color="transparent")
            left.pack(side="left", fill="x", expand=True, padx=12, pady=8)

            top_line = ctk.CTkFrame(left, fg_color="transparent")
            top_line.pack(fill="x")
            ctk.CTkLabel(
                top_line,
                text=f"{icon}  {cat}",
                font=ctk.CTkFont(size=13, weight="bold"),
            ).pack(side="left")
            ctk.CTkLabel(
                top_line,
                text=f"  •  {tag}  •  {cnt} record(s)",
                text_color="#94a3b8",
                font=ctk.CTkFont(size=11),
            ).pack(side="left")

            ctk.CTkLabel(
                top_line,
                text=f"{currency}{amt:,.2f}  ({pct:.1f}%)",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=color if amt > 0 else "#64748b",
            ).pack(side="right")

            bar = ctk.CTkProgressBar(left, height=8, progress_color=color)
            bar.pack(fill="x", pady=(6, 0))
            bar.set(min(pct / 100.0, 1.0))

    @staticmethod
    def _filter_rows_for_period(rows, start_date, end_date):
        filtered = []
        for item in rows or []:
            row_date = str(item.get("date_spent") or item.get("date") or "")
            if start_date and row_date < start_date:
                continue
            if end_date and row_date > end_date:
                continue
            filtered.append(item)
        return filtered

    def _render_empty_breakdown(self, title, subtitle, show_reset=False):
        for widget in self.breakdown_container.winfo_children():
            widget.destroy()

        box = ctk.CTkFrame(self.breakdown_container, corner_radius=10, fg_color="#161b26")
        box.pack(fill="x", pady=8)

        ctk.CTkLabel(
            box,
            text=title,
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(pady=(18, 4))
        ctk.CTkLabel(
            box,
            text=subtitle,
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
            wraplength=640,
        ).pack(pady=(0, 14))

        actions = ctk.CTkFrame(box, fg_color="transparent")
        actions.pack(pady=(0, 18))

        if show_reset:
            ctk.CTkButton(
                actions,
                text="Show All Time",
                width=130,
                fg_color="#334155",
                hover_color="#475569",
                command=lambda: (self.selected_period.set("All Time"), self.refresh()),
            ).pack(side="left", padx=6)

        if self.on_add_expense and not self.is_demo:
            ctk.CTkButton(
                actions,
                text="Add Expense",
                width=130,
                fg_color="#2ecc71",
                hover_color="#27ae60",
                text_color="#0f172a",
                font=ctk.CTkFont(size=12, weight="bold"),
                command=self.on_add_expense,
            ).pack(side="left", padx=6)

    def _export_period_csv(self):
        if self.is_demo:
            messagebox.showwarning(
                "Demo Preview",
                "Demo sample data cannot be exported as real user records.",
                parent=self.winfo_toplevel(),
            )
            return

        if not self.filtered_expenses:
            messagebox.showinfo(
                "Nothing to Export",
                "There are no saved expenses matching the selected reporting period.",
                parent=self.winfo_toplevel(),
            )
            return

        file_path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title="Export Period Expenses to CSV",
            defaultextension=".csv",
            initialfile=f"expenses_dashboard_{date.today().isoformat()}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not file_path:
            return

        try:
            count = export_expenses_to_csv(self.filtered_expenses, file_path, is_demo=self.is_demo)
        except DatabaseError as exc:
            messagebox.showerror("Export Failed", str(exc), parent=self.winfo_toplevel())
            return

        messagebox.showinfo(
            "Export Complete",
            f"Exported {count} expense record(s) to:\n{file_path}",
            parent=self.winfo_toplevel(),
        )


if __name__ == "__main__":
    class _PreviewDatabase:
        """Hardcoded sample data source strictly for standalone demo preview."""

        def get_currency(self):
            return "₹"

        def get_available_months(self):
            return ["2026-12"]

        def list_expenses(self, period="All Time"):
            sample = [
                ("Food & Groceries", 4200, "Weekly groceries (Demo)", "UPI"),
                ("Shopping", 1850, "Clothing item (Demo)", "Debit Card"),
                ("Transportation", 1200, "Metro pass (Demo)", "UPI"),
                ("Entertainment", 900, "Movie tickets (Demo)", "Cash"),
                ("Bills & Utilities", 2400, "Electricity bill (Demo)", "Bank Transfer"),
            ]
            return [
                {
                    "id": idx + 1,
                    "date_spent": "2026-12-10",
                    "amount": amount,
                    "category": category,
                    "description": desc,
                    "payment_method": method,
                }
                for idx, (category, amount, desc, method) in enumerate(sample)
            ]

    ctk.set_appearance_mode("dark")
    app = ctk.CTk()
    app.title("Expense Categories — Demo Preview (Sample Data)")
    app.geometry("1140x840")
    CategoriesFrame(app, _PreviewDatabase(), is_demo=True).pack(fill="both", expand=True)
    app.mainloop()
