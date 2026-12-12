"""
categories.py - Expense Categories Analysis & Visualization (Pie & Bar Charts).

Handles the 9 standardized expense categories, computes category-wise metrics
with Pandas, and renders dark-themed Matplotlib pie and bar charts.
"""

import customtkinter as ctk
import numpy as np
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

try:
    from database import EXPENSE_CATEGORIES
except ModuleNotFoundError as exc:
    if exc.name != "database":
        raise
    # Local categories for running this page without the main application.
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


def analyze_category_spending(transactions, selected_month="All Months"):
    """
    Analyze expense transactions by category using Pandas.

    Returns a dictionary containing category_totals, category_percentages,
    category_counts, total_expenses, highest_category, highest_amount, and highest_pct.
    """
    base_totals = {cat: 0.0 for cat in CATEGORY_ORDER}
    base_pcts = {cat: 0.0 for cat in CATEGORY_ORDER}
    base_counts = {cat: 0 for cat in CATEGORY_ORDER}

    df = pd.DataFrame(transactions or [])
    if df.empty or not {"type", "date", "amount", "category"}.issubset(df.columns):
        return {
            "category_totals": base_totals,
            "category_percentages": base_pcts,
            "category_counts": base_counts,
            "total_expenses": 0.0,
            "highest_category": "—",
            "highest_amount": 0.0,
            "highest_pct": 0.0,
            "active_categories": 0,
        }

    exp_df = df[df["type"].astype(str).str.lower() == "expense"].copy()
    exp_df["date"] = pd.to_datetime(exp_df["date"], errors="coerce")
    exp_df["amount"] = pd.to_numeric(exp_df["amount"], errors="coerce")
    exp_df = exp_df.dropna(subset=["date", "amount"])

    if exp_df.empty:
        return {
            "category_totals": base_totals,
            "category_percentages": base_pcts,
            "category_counts": base_counts,
            "total_expenses": 0.0,
            "highest_category": "—",
            "highest_amount": 0.0,
            "highest_pct": 0.0,
            "active_categories": 0,
        }

    exp_df["month"] = exp_df["date"].dt.strftime("%Y-%m")
    if selected_month and selected_month != "All Months":
        exp_df = exp_df[exp_df["month"] == selected_month]

    if exp_df.empty:
        return {
            "category_totals": base_totals,
            "category_percentages": base_pcts,
            "category_counts": base_counts,
            "total_expenses": 0.0,
            "highest_category": "—",
            "highest_amount": 0.0,
            "highest_pct": 0.0,
            "active_categories": 0,
        }

    grouped = exp_df.groupby("category")["amount"].agg(["sum", "count"])
    for cat in CATEGORY_ORDER:
        if cat in grouped.index:
            base_totals[cat] = float(grouped.loc[cat, "sum"])
            base_counts[cat] = int(grouped.loc[cat, "count"])

    total_expenses = float(sum(base_totals.values()))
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
        "highest_category": highest_category,
        "highest_amount": highest_amount,
        "highest_pct": highest_pct,
        "active_categories": active_categories,
    }


def plot_category_pie(fig, ax, category_totals, currency="₹", title="Category Spending Share"):
    """Render a pie/donut chart for non-zero expense categories."""
    ax.clear()
    style_dark_chart(fig, ax)

    non_zero = [(c, v) for c, v in category_totals.items() if v > 0]
    if not non_zero:
        ax.text(
            0.5,
            0.5,
            "No expense data for this period",
            ha="center",
            va="center",
            color="#94a3b8",
            fontsize=11
        )
        ax.axis("off")
        return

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
        bbox_to_anchor=(0.98, 0.5),
        fontsize=8,
        frameon=False,
    )
    for text in legend.get_texts():
        text.set_color("#e2e8f0")
    ax.set_title(title, fontsize=11.5, fontweight="bold", pad=10)


def plot_category_bar(fig, ax, category_totals, currency="₹", title="Category-Wise Comparison"):
    """Render a horizontal or vertical bar chart comparing category expenses."""
    ax.clear()
    style_dark_chart(fig, ax)

    non_zero = [(c, v) for c, v in category_totals.items() if v > 0]
    if not non_zero:
        ax.text(
            0.5,
            0.5,
            "No expense data for this period",
            ha="center",
            va="center",
            color="#94a3b8",
            fontsize=11,
        )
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

    ax.set_title(title, fontsize=11.5, fontweight="bold", pad=10)
    ax.set_ylabel(f"Amount ({currency})", fontsize=9)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(cats, rotation=28, ha="right", fontsize=8)
    ax.set_ylim(0, max(vals) * 1.2)
    ax.grid(axis="y", color="#334155", alpha=0.5, linestyle="--")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


class CategoriesFrame(ctk.CTkScrollableFrame):
    """Category-wise spending breakdown page with Pie and Bar charts."""

    def __init__(self, master, db, user_id=1):
        super().__init__(master, fg_color="transparent")
        self.db = db
        self.user_id = user_id
        self.selected_month = ctk.StringVar(value="All Months")
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(16, 8))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_col,
            text="Expense Categories & Visual Analytics",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Analyze spending across all 9 expense categories with Pie and Bar charts",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        filter_box = ctk.CTkFrame(header, fg_color="transparent")
        filter_box.pack(side="right")
        ctk.CTkLabel(filter_box, text="Month:", font=ctk.CTkFont(size=12)).pack(
            side="left", padx=(0, 6)
        )
        self.month_menu = ctk.CTkOptionMenu(
            filter_box,
            variable=self.selected_month,
            values=["All Months"],
            command=lambda _: self.refresh(),
            width=145,
        )
        self.month_menu.pack(side="left")

        # KPI Cards
        kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        kpi_row.pack(fill="x", padx=22, pady=6)
        for col in range(3):
            kpi_row.grid_columnconfigure(col, weight=1, uniform="cat_kpis")

        self.card_total = self._make_kpi_card(kpi_row, 0, "Total Categorized Expenses", "₹0.00", "#e74c3c")
        self.card_top = self._make_kpi_card(kpi_row, 1, "Highest Spending Category", "—", "#f39c12")
        self.card_active = self._make_kpi_card(kpi_row, 2, "Active Categories", "0 / 9", "#3498db")

        # Side-by-side Charts
        charts_row = ctk.CTkFrame(self, fg_color="transparent")
        charts_row.pack(fill="x", padx=22, pady=10)
        charts_row.grid_columnconfigure(0, weight=1)
        charts_row.grid_columnconfigure(1, weight=1)

        pie_card = ctk.CTkFrame(charts_row, corner_radius=12, fg_color="#1f2430")
        pie_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.pie_fig = Figure(figsize=(5.3, 3.6), dpi=96)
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
            card, text=value, text_color=color, font=ctk.CTkFont(size=19, weight="bold")
        )
        lbl.pack(anchor="w", padx=14, pady=(0, 12))
        return lbl

    def refresh(self):
        """Reload transactions and redraw charts and category breakdown."""
        user = self.db.get_user(self.user_id)
        currency = user.get("currency", "₹")
        months = ["All Months"] + self.db.get_available_months(self.user_id)
        self.month_menu.configure(values=months)
        if self.selected_month.get() not in months:
            self.selected_month.set("All Months")

        active_month = self.selected_month.get()
        rows = self.db.get_transactions(self.user_id)
        analysis = analyze_category_spending(rows, selected_month=active_month)

        self.card_total.configure(text=f"{currency}{analysis['total_expenses']:,.2f}")
        if analysis["highest_category"] == "—":
            self.card_top.configure(text="No Expenses")
        else:
            self.card_top.configure(
                text=f"{analysis['highest_category']} ({analysis['highest_pct']:.1f}%)"
            )
        self.card_active.configure(text=f"{analysis['active_categories']} / {len(CATEGORY_ORDER)}")

        plot_category_pie(
            self.pie_fig,
            self.pie_ax,
            analysis["category_totals"],
            currency=currency,
            title=f"Spending Distribution ({active_month})",
        )
        self.pie_fig.tight_layout()
        self.pie_canvas.draw()

        plot_category_bar(
            self.bar_fig,
            self.bar_ax,
            analysis["category_totals"],
            currency=currency,
            title=f"Category Totals ({active_month})",
        )
        self.bar_fig.tight_layout()
        self.bar_canvas.draw()

        for widget in self.breakdown_container.winfo_children():
            widget.destroy()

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
                text=f"  •  {tag}  •  {cnt} tx",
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


if __name__ == "__main__":
    class _PreviewDatabase:
        """Sample in-memory data source for a standalone preview."""

        def get_user(self, user_id):
            return {"currency": "₹"}

        def get_available_months(self, user_id):
            return ["2026-12"]

        def get_transactions(self, user_id):
            sample = [
                ("Food & Groceries", 4200),
                ("Shopping", 1850),
                ("Transportation", 1200),
                ("Entertainment", 900),
                ("Bills & Utilities", 2400),
            ]
            return [
                {
                    "type": "expense",
                    "date": "2026-12-10",
                    "amount": amount,
                    "category": category,
                }
                for category, amount in sample
            ]

    ctk.set_appearance_mode("dark")
    app = ctk.CTk()
    app.title("Expense Categories Preview")
    app.geometry("1120x820")
    CategoriesFrame(app, _PreviewDatabase()).pack(fill="both", expand=True)
    app.mainloop()

