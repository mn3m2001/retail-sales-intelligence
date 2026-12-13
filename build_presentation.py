"""Build a 10-slide executive presentation (PPTX + interactive HTML) for DEPI."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "sales.db"
ARTIFACTS_DIR = BASE_DIR / "artifacts"
ASSETS_DIR = BASE_DIR / "presentation_assets"
PPTX_PATH = BASE_DIR / "build" / "Retail_Sales_Intelligence_Presentation.pptx"
HTML_PATH = BASE_DIR / "presentation.html"

# Executive palette
NAVY = RGBColor(15, 23, 42)       # #0F172A
BLUE = RGBColor(37, 99, 235)      # #2563EB
SKY = RGBColor(14, 165, 233)      # #0EA5E9
EMERALD = RGBColor(22, 163, 74)   # #16A34A
AMBER = RGBColor(217, 119, 6)     # #D97706
SLATE = RGBColor(71, 85, 105)     # #475569
MUTED = RGBColor(100, 116, 139)   # #64748B
BORDER = RGBColor(226, 232, 240)  # #E2E8F0
LIGHT_BG = RGBColor(248, 250, 252)  # #F8FAFC
WHITE = RGBColor(255, 255, 255)


def load_data() -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    with closing(sqlite3.connect(DB_PATH)) as con:
        df = pd.read_sql(
            """
            SELECT w.week_start AS date, s.store_id, st.state_id,
                   s.item_id, i.dept_id, i.cat_id,
                   s.units_sold, s.sell_price, s.revenue
            FROM sales s
            JOIN stores st ON st.store_id = s.store_id
            JOIN items i ON i.item_id = s.item_id
            JOIN weeks w ON w.wm_yr_wk = s.wm_yr_wk
            """,
            con,
            parse_dates=["date"],
        )
    df["month"] = df["date"].dt.month
    metrics = json.loads((ARTIFACTS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    weekly_eval = pd.read_csv(ARTIFACTS_DIR / "test_weekly_actual_vs_pred.csv", parse_dates=["date"])
    return df, metrics, weekly_eval


def generate_charts(df: pd.DataFrame, metrics: dict, weekly_eval: pd.DataFrame) -> dict[str, Path]:
    meta = metrics["metadata"]
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#CBD5E1",
            "axes.labelcolor": "#0F172A",
            "xtick.color": "#334155",
            "ytick.color": "#334155",
            "text.color": "#0F172A",
            "font.size": 10,
        }
    )

    paths: dict[str, Path] = {}

    # 1. Category Revenue & Store Comparison
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), dpi=220)
    cat_rev = df.groupby("cat_id")["revenue"].sum().sort_values(ascending=False) / 1e6
    colors_cat = ["#2563EB", "#10B981", "#F59E0B"]
    bars = axes[0].bar(cat_rev.index, cat_rev.values, color=colors_cat[: len(cat_rev)], width=0.55)
    axes[0].set_title("Revenue by Category ($ Millions)", fontweight="bold", pad=10)
    axes[0].set_ylabel("Revenue ($M)")
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].spines[["top", "right"]].set_visible(False)
    for b in bars:
        axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3, f"${b.get_height():.2f}M", ha="center", fontsize=9.5, fontweight="bold")
    axes[0].set_ylim(0, cat_rev.max() * 1.18)

    store_rev = df.groupby(["store_id", "state_id"], as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
    store_rev["rev_m"] = store_rev["revenue"] / 1e6
    state_colors = {"CA": "#2563EB", "TX": "#10B981", "WI": "#F59E0B"}
    bar_colors = [state_colors.get(s, "#64748B") for s in store_rev["state_id"]]
    bars2 = axes[1].bar(store_rev["store_id"], store_rev["rev_m"], color=bar_colors, width=0.6)
    axes[1].set_title("Revenue by Store & State ($ Millions)", fontweight="bold", pad=10)
    axes[1].set_ylabel("Revenue ($M)")
    axes[1].tick_params(axis="x", rotation=25)
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    axes[1].spines[["top", "right"]].set_visible(False)
    for b in bars2:
        axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08, f"{b.get_height():.2f}", ha="center", fontsize=8.5)
    axes[1].set_ylim(0, store_rev["rev_m"].max() * 1.15)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in state_colors.values()]
    axes[1].legend(handles, state_colors.keys(), title="State", frameon=False, loc="upper right")

    fig.tight_layout(pad=1.6)
    p1 = ASSETS_DIR / "chart_category_store.png"
    fig.savefig(p1, dpi=220, facecolor="white")
    plt.close(fig)
    paths["category_store"] = p1

    # 2. Monthly Seasonality & Top 5 Items
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), dpi=220)
    month_avg = df.groupby("month")["units_sold"].mean()
    m_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    m_colors = ["#2563EB" if m in (6, 7, 8, 9) else "#94A3B8" for m in month_avg.index]
    bars_m = axes[0].bar(m_names, month_avg.values, color=m_colors, width=0.62)
    axes[0].set_title("Monthly Seasonality (Avg Units / Item-Store-Week)", fontweight="bold", pad=10)
    axes[0].set_ylabel("Avg Units")
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].spines[["top", "right"]].set_visible(False)
    axes[0].set_ylim(0, month_avg.max() * 1.18)
    for b in bars_m:
        axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, f"{b.get_height():.1f}", ha="center", fontsize=8)

    top5 = df.groupby("item_id")["revenue"].sum().sort_values(ascending=False).head(5).sort_values() / 1e6
    bars_t = axes[1].barh(top5.index, top5.values, color="#16A34A", height=0.55)
    axes[1].set_title("Top 5 Items by Total Revenue ($ Millions)", fontweight="bold", pad=10)
    axes[1].set_xlabel("Revenue ($M)")
    axes[1].grid(axis="x", linestyle="--", alpha=0.4)
    axes[1].spines[["top", "right"]].set_visible(False)
    axes[1].set_xlim(0, top5.max() * 1.22)
    for b in bars_t:
        axes[1].text(b.get_width() + 0.03, b.get_y() + b.get_height() / 2, f"${b.get_width():.2f}M", va="center", fontsize=9, fontweight="bold")

    fig.tight_layout(pad=1.6)
    p2 = ASSETS_DIR / "chart_seasonality_top_items.png"
    fig.savefig(p2, dpi=220, facecolor="white")
    plt.close(fig)
    paths["seasonality_top"] = p2

    # 3. Model Benchmark & Category MAE
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), dpi=220)
    mdf = pd.DataFrame(metrics["models"])
    short_names = [
        "Rule: Last Wk",
        "Rule: Last Yr",
        "Rule: 4-Wk Avg",
        "Linear Reg",
        "Random Forest",
        "Grad Boosting",
    ]
    x = np.arange(len(mdf))
    w = 0.36
    axes[0].bar(x - w / 2, mdf["MAE"], width=w, label="MAE", color="#2563EB")
    axes[0].bar(x + w / 2, mdf["RMSE"], width=w, label="RMSE", color="#94A3B8")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(short_names, rotation=20, ha="right", fontsize=8.8)
    axes[0].set_ylabel("Error (Units)")
    axes[0].set_title("6-Model Benchmark (Lower Error is Better)", fontweight="bold", pad=10)
    axes[0].legend(frameon=False)
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    axes[0].spines[["top", "right"]].set_visible(False)

    cdf = pd.DataFrame(metrics["category_mae"])
    xc = np.arange(len(cdf))
    b1 = axes[1].bar(xc - w / 2, cdf["rule_abs_err"], width=w, label="Last-Week Rule", color="#F59E0B")
    b2 = axes[1].bar(xc + w / 2, cdf["gb_abs_err"], width=w, label="Gradient Boosting", color="#16A34A")
    axes[1].set_xticks(xc)
    axes[1].set_xticklabels(cdf["cat_id"], fontsize=9.5)
    axes[1].set_ylabel("MAE (Units)")
    axes[1].set_title("MAE Reduction Across Every Category", fontweight="bold", pad=10)
    axes[1].legend(frameon=False)
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    axes[1].spines[["top", "right"]].set_visible(False)
    for b in list(b1) + list(b2):
        axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3, f"{b.get_height():.2f}", ha="center", fontsize=8.5)
    axes[1].set_ylim(0, max(cdf["rule_abs_err"].max(), cdf["gb_abs_err"].max()) * 1.18)

    fig.tight_layout(pad=1.6)
    p3 = ASSETS_DIR / "chart_model_benchmark.png"
    fig.savefig(p3, dpi=220, facecolor="white")
    plt.close(fig)
    paths["benchmark"] = p3

    # 4. Week Holdout Actual vs Predicted
    we_agg = weekly_eval.groupby("date", as_index=False)[["units_sold", "predicted_gb", "predicted_rule"]].sum()
    fig, ax = plt.subplots(figsize=(11.5, 4.1), dpi=220)
    ax.plot(we_agg["date"], we_agg["units_sold"] / 1000, label="Actual Weekly Units", color="#0F172A", linewidth=2.3)
    ax.plot(we_agg["date"], we_agg["predicted_gb"] / 1000, label="Gradient Boosting Forecast", color="#2563EB", linewidth=2.0)
    ax.plot(we_agg["date"], we_agg["predicted_rule"] / 1000, label="Baseline: Same as Last Week", color="#94A3B8", linewidth=1.6, linestyle="--")
    ax.set_title(f"{meta['test_weeks']}-Week Holdout Test Period: Actual vs Predicted Total Weekly Units (Thousands)", fontweight="bold", pad=10)
    ax.set_ylabel("Units Sold (Thousands)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(top=(we_agg["units_sold"].max() / 1000) * 1.18)
    ax.legend(frameon=False, loc="upper right", ncol=3)
    fig.tight_layout(pad=1.4)
    p4 = ASSETS_DIR / "chart_actual_vs_pred.png"
    fig.savefig(p4, dpi=220, facecolor="white")
    plt.close(fig)
    paths["actual_vs_pred"] = p4

    return paths


def add_header(slide, tag: str, title: str, slide_num: int) -> None:
    # Top accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()

    # Tag pill
    tb_tag = slide.shapes.add_textbox(Inches(0.65), Inches(0.28), Inches(5.0), Inches(0.32))
    p_tag = tb_tag.text_frame.paragraphs[0]
    p_tag.text = tag.upper()
    p_tag.font.size = Pt(10.5)
    p_tag.font.bold = True
    p_tag.font.color.rgb = BLUE

    # Title
    tb_title = slide.shapes.add_textbox(Inches(0.65), Inches(0.56), Inches(11.8), Inches(0.55))
    p_title = tb_title.text_frame.paragraphs[0]
    p_title.text = title
    p_title.font.size = Pt(24)
    p_title.font.bold = True
    p_title.font.color.rgb = NAVY

    # Footer
    tb_foot = slide.shapes.add_textbox(Inches(0.65), Inches(7.05), Inches(10.5), Inches(0.3))
    p_foot = tb_foot.text_frame.paragraphs[0]
    p_foot.text = "DEPI Graduation Project  |  Retail Demand & Sales Intelligence"
    p_foot.font.size = Pt(9.5)
    p_foot.font.color.rgb = MUTED

    tb_num = slide.shapes.add_textbox(Inches(11.8), Inches(7.05), Inches(0.9), Inches(0.3))
    p_num = tb_num.text_frame.paragraphs[0]
    p_num.alignment = PP_ALIGN.RIGHT
    p_num.text = f"{slide_num} / 10"
    p_num.font.size = Pt(9.5)
    p_num.font.bold = True
    p_num.font.color.rgb = SLATE


def add_card(slide, left: float, top: float, width: float, height: float, title: str, bullets: list[str], accent: RGBColor = BLUE, bg: RGBColor = WHITE) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = bg
    card.line.color.rgb = BORDER
    card.line.width = Pt(1)

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.07))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(top + 0.18), Inches(width - 0.44), Inches(height - 0.3))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(14.5)
    p0.font.bold = True
    p0.font.color.rgb = NAVY
    p0.space_after = Pt(8)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"•  {b}"
        p.font.size = Pt(12)
        p.font.color.rgb = SLATE
        p.space_after = Pt(6)


def add_kpi_box(slide, left: float, top: float, width: float, height: float, label: str, value: str, sub: str, accent: RGBColor = BLUE) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.adjustments[0] = 0.06
    card.fill.solid()
    card.fill.fore_color.rgb = WHITE
    card.line.color.rgb = BORDER
    card.line.width = Pt(1)

    tb = slide.shapes.add_textbox(Inches(left + 0.16), Inches(top + 0.14), Inches(width - 0.32), Inches(height - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = label.upper()
    p1.font.size = Pt(9.5)
    p1.font.bold = True
    p1.font.color.rgb = MUTED

    p2 = tf.add_paragraph()
    p2.text = value
    p2.font.size = Pt(22)
    p2.font.bold = True
    p2.font.color.rgb = accent
    p2.space_before = Pt(2)
    p2.space_after = Pt(2)

    p3 = tf.add_paragraph()
    p3.text = sub
    p3.font.size = Pt(9.5)
    p3.font.color.rgb = SLATE


def set_notes(slide, notes_text: str) -> None:
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = notes_text


def build_pptx(chart_paths: dict[str, Path], metrics: dict) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    meta = metrics["metadata"]
    gb = [m for m in metrics["models"] if m["model"] == "Gradient Boosting"][0]
    rule = [m for m in metrics["models"] if m["model"] == "Rule: same as last week"][0]

    # --- SLIDE 1: TITLE ---
    s1 = prs.slides.add_slide(blank_layout)
    bg1 = s1.background.fill
    bg1.solid()
    bg1.fore_color.rgb = NAVY

    accent_bar = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.85), Inches(1.55), Inches(1.1), Inches(0.08))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = SKY
    accent_bar.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.85), Inches(1.85), Inches(11.4), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "Retail Demand & Sales Intelligence"
    p.font.size = Pt(44)
    p.font.bold = True
    p.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    p2.text = "End-to-End SQL Analytics, Machine Learning Forecasting & Live Interactive Streamlit App"
    p2.font.size = Pt(19)
    p2.font.color.rgb = RGBColor(148, 163, 184)
    p2.space_before = Pt(14)

    # Bottom metadata strip
    meta_box = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(4.85), Inches(11.6), Inches(1.45))
    meta_box.adjustments[0] = 0.08
    meta_box.fill.solid()
    meta_box.fill.fore_color.rgb = RGBColor(30, 41, 59)
    meta_box.line.color.rgb = RGBColor(51, 65, 85)

    mtf = meta_box.text_frame
    mtf.word_wrap = True
    mtf.margin_left = Inches(0.35)
    mtf.margin_top = Inches(0.25)
    mp1 = mtf.paragraphs[0]
    mp1.text = "DEPI Graduation Project  |  Data Science & Analytics Track"
    mp1.font.size = Pt(15)
    mp1.font.bold = True
    mp1.font.color.rgb = SKY
    mp2 = mtf.add_paragraph()
    mp2.text = "Dataset: Walmart M5 Top 105 Items  •  10 Stores  •  3 States (CA, TX, WI)  •  277 Full Weeks (2011–2016)"
    mp2.font.size = Pt(13)
    mp2.font.color.rgb = RGBColor(226, 232, 240)
    mp2.space_before = Pt(8)
    set_notes(s1, "Welcome the committee. Introduce Retail Demand & Sales Intelligence: an end-to-end retail analytics and next-week demand forecasting system.")

    # --- SLIDE 2: PROBLEM & PIPELINE ---
    s2 = prs.slides.add_slide(blank_layout)
    s2.background.fill.solid()
    s2.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s2, "01 · Problem & Architecture", "Business Questions & End-to-End Solution Pipeline", 2)

    add_card(
        s2, 0.65, 1.35, 5.85, 2.55,
        "Core Business Questions",
        [
            "What drives revenue? Which categories, stores, states, and months generate the most sales?",
            "Can a Machine Learning model forecast next week's item-store demand more accurately than 'same as last week'?",
            "How can managers interact with forecasts and price scenarios without writing code?",
        ],
        accent=BLUE,
    )
    add_card(
        s2, 6.80, 1.35, 5.85, 2.55,
        "Key Design Decisions",
        [
            "Clean relational SQLite database (sales.db) instead of flat CSVs alone.",
            "Strict chronological split (no random shuffling) to prevent future data leakage.",
            "Honest evaluation against 3 simple baseline rules before claiming ML value.",
        ],
        accent=EMERALD,
    )
    add_card(
        s2, 0.65, 4.18, 12.0, 2.55,
        "End-to-End Pipeline (From Raw CSVs to Live Decision App)",
        [
            "1. Ingestion & Cleaning: 3 Walmart M5 CSVs -> removed partial first/last weeks -> 277 full weeks (290,850 rows).",
            "2. Relational Storage: Normalized into 4 SQLite tables (stores, items, weeks, sales) with foreign keys.",
            "3. Feature Engineering & ML: Date-aligned lags (1, 2, 3, 52 weeks) -> trained Linear Regression, Random Forest, Gradient Boosting.",
            "4. Delivery: Exported trained model (409.7 KB) into a 4-tab Streamlit App + HTML Dashboard + Business Report.",
        ],
        accent=SKY,
    )
    set_notes(s2, "Explain the two core business questions and walk through the 4-stage pipeline from raw CSVs to SQLite, ML, and the live Streamlit app.")

    # --- SLIDE 3: DATASET & SQL SCHEMA ---
    s3 = prs.slides.add_slide(blank_layout)
    s3.background.fill.solid()
    s3.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s3, "02 · Data & SQL Engineering", "Dataset Scope, Data Quality & 4-Table SQLite Schema", 3)

    add_kpi_box(s3, 0.65, 1.35, 2.8, 1.35, "Total Rows", "290,850", "0 missing values, 0 duplicates", BLUE)
    add_kpi_box(s3, 3.70, 1.35, 2.8, 1.35, "Time Span", "277 Weeks", "Jan 2011 – May 2016", SKY)
    add_kpi_box(s3, 6.75, 1.35, 2.8, 1.35, "Product Scope", "105 Items", "Top 15 in each of 7 depts", EMERALD)
    add_kpi_box(s3, 9.80, 1.35, 2.85, 1.35, "Store Footprint", "10 Stores", "Across CA, TX, WI", AMBER)

    add_card(
        s3, 0.65, 2.95, 5.85, 3.8,
        "SQLite Schema (sales.db)",
        [
            "stores (store_id, state_id) — 10 stores across 3 states.",
            "items (item_id, dept_id, cat_id) — 105 items across 3 categories.",
            "weeks (wm_yr_wk, week_start, event_days, snap_ca/tx/wi).",
            "sales (sale_id, wm_yr_wk, store_id, item_id, units_sold, sell_price, revenue) linked via foreign keys.",
        ],
        accent=BLUE,
    )
    add_card(
        s3, 6.80, 2.95, 5.85, 3.8,
        "Data Quality & Honesty Rules",
        [
            "Removed incomplete first & last weeks so every week has exactly 7 days.",
            "6.6% of rows (19,190) lack a sell_price; all of them have 0 units sold — revenue left NULL rather than imputed.",
            "~17% of item-store-week rows have zero sales (intermittent demand even among top sellers).",
            "Scope note: Kaggle license is 'Unknown', used strictly for coursework.",
        ],
        accent=AMBER,
    )
    set_notes(s3, "Highlight the 4-table SQLite schema and the careful handling of missing prices and partial weeks.")

    # --- SLIDE 4: EXECUTIVE KPIS & DRIVERS ---
    s4 = prs.slides.add_slide(blank_layout)
    s4.background.fill.solid()
    s4.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s4, "03 · Revenue Drivers", "Executive KPIs & Category / Store Performance", 4)

    add_kpi_box(s4, 0.65, 1.25, 2.8, 1.25, "Total Revenue", "$22.66M", "277 full weeks", BLUE)
    add_kpi_box(s4, 3.70, 1.25, 2.8, 1.25, "Units Sold", "13.97M", "Total unit volume", EMERALD)
    add_kpi_box(s4, 6.75, 1.25, 2.8, 1.25, "Avg Unit Price", "$1.62", "Weighted by priced units", SKY)
    add_kpi_box(s4, 9.80, 1.25, 2.85, 1.25, "Avg Units / Week", "48.0", "Per item-store-week", AMBER)

    s4.shapes.add_picture(str(chart_paths["category_store"]), Inches(0.65), Inches(2.68), width=Inches(12.0))
    set_notes(s4, "Point out that Foods generates $18.37M out of $22.66M (81%), and CA_3 ($4.15M) is the largest store.")

    # --- SLIDE 5: SEASONALITY & CONCENTRATION ---
    s5 = prs.slides.add_slide(blank_layout)
    s5.background.fill.solid()
    s5.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s5, "04 · Patterns & Concentration", "Summer Peak Seasonality & Top-10 Revenue Concentration", 5)

    s5.shapes.add_picture(str(chart_paths["seasonality_top"]), Inches(0.65), Inches(1.25), width=Inches(12.0))

    add_card(
        s5, 0.65, 5.42, 3.85, 1.4,
        "45% Concentration",
        ["Top 10 items alone generate 45% of total revenue (led by FOODS_3_586 at $1.48M)."],
        accent=EMERALD,
    )
    add_card(
        s5, 4.72, 5.42, 3.85, 1.4,
        "Jun–Sep Peak Season",
        ["Demand rises to 51–54 units/week (peaking in August at 53.8) vs 45 in Dec–Jan."],
        accent=BLUE,
    )
    add_card(
        s5, 8.80, 5.42, 3.85, 1.4,
        "Discount Lift (Observed)",
        ["Weeks with >2% price drop average 62.8 units vs 49.4 in normal weeks (correlation)."],
        accent=AMBER,
    )
    set_notes(s5, "Emphasize summer seasonality (June-September), 45% revenue concentration in top 10 items, and the observed discount association.")

    # --- SLIDE 6: FORECASTING METHODOLOGY ---
    s6 = prs.slides.add_slide(blank_layout)
    s6.background.fill.solid()
    s6.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s6, "05 · Forecasting Design", "Feature Engineering & Chronological Split", 6)

    add_card(
        s6, 0.65, 1.35, 5.85, 3.3,
        "Date-Aligned Lag Features",
        [
            "Lags (1, 2, 3, and 52 weeks) + 4-week rolling mean (mean4) matched by exact calendar date, not row index.",
            "Calendar & promo inputs: week_of_year, month, event_days, snap_days, and planned sell_price.",
            "Target week's actual sales are strictly excluded from all features.",
        ],
        accent=BLUE,
    )
    add_card(
        s6, 6.80, 1.35, 5.85, 3.3,
        "Chronological Train / Test Split",
        [
            f"Training set: {meta['train_rows']:,} rows ({meta['train_start']} to {meta['train_end']}).",
            f"Holdout test set: {meta['test_rows']:,} rows — {meta['test_weeks']} weeks ({meta['test_start']} to {meta['test_end']}).",
            "All 3 baseline rules and 3 ML models evaluated on the exact same 57,709 test rows.",
        ],
        accent=EMERALD,
    )
    add_card(
        s6, 0.65, 4.90, 12.0, 1.85,
        "Why Benchmark Against Simple Rules?",
        [
            "R2 looks high (~0.90) because stores and items vary widely in volume. Comparing MAE and RMSE directly against 'Same as Last Week' and '4-Week Average' is the honest way to prove real predictive value.",
        ],
        accent=AMBER,
    )
    set_notes(s6, "Explain date-aligned lag matching (preventing missing-week shift bugs) and why we benchmark against simple rules.")

    # --- SLIDE 7: MODEL BENCHMARK ---
    s7 = prs.slides.add_slide(blank_layout)
    s7.background.fill.solid()
    s7.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s7, "06 · Model Evaluation", "Gradient Boosting Outperforms All Baselines Across Every Category", 7)

    add_kpi_box(s7, 0.65, 1.25, 2.8, 1.25, "Best Model", "Grad Boosting", "HistGradientBoostingRegressor", BLUE)
    add_kpi_box(s7, 3.70, 1.25, 2.8, 1.25, "Test MAE", f"{gb['MAE']:.2f}", f"{meta['mae_improvement_pct']}% lower vs {rule['MAE']:.2f} rule", EMERALD)
    add_kpi_box(s7, 6.75, 1.25, 2.8, 1.25, "Test RMSE", f"{gb['RMSE']:.2f}", f"{meta['rmse_improvement_pct']}% lower vs {rule['RMSE']:.2f} rule", SKY)
    add_kpi_box(s7, 9.80, 1.25, 2.85, 1.25, "Test R2", f"{gb['R2']:.3f}", f"Avg test demand: {meta['test_mean_units']} units", AMBER)

    s7.shapes.add_picture(str(chart_paths["benchmark"]), Inches(0.65), Inches(2.68), width=Inches(12.0))
    set_notes(s7, "Show that Gradient Boosting beats the best simple rule by 11.3% in MAE and 12.2% in RMSE, and improves error across FOODS, HOUSEHOLD, and HOBBIES.")

    # --- SLIDE 8: WEEK HOLDOUT ---
    s8 = prs.slides.add_slide(blank_layout)
    s8.background.fill.solid()
    s8.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s8, "07 · Holdout Tracking", f"{meta['test_weeks']}-Week Test Period: Actual vs Predicted Weekly Demand", 8)

    s8.shapes.add_picture(str(chart_paths["actual_vs_pred"]), Inches(0.65), Inches(1.30), width=Inches(12.0))

    add_card(
        s8, 0.65, 5.48, 12.0, 1.35,
        "Honest Assessment of Forecast Accuracy",
        [
            "The gain over 'same as last week' is real and consistent across all 3 categories, but an average error of ~12 units per item-store-week remains. The model is best used as a data-driven replenishment starting point with human review on volatile SKUs.",
        ],
        accent=BLUE,
    )
    set_notes(s8, f"Walk through the {meta['test_weeks']}-week holdout tracking chart and give an honest, senior-level assessment of the ~12-unit average error.")

    # --- SLIDE 9: LIVE STREAMLIT APP ---
    s9 = prs.slides.add_slide(blank_layout)
    s9.background.fill.solid()
    s9.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s9, "08 · Live Application Demo", "Interactive Streamlit App (Local & Cloud-Ready)", 9)

    add_card(
        s9, 0.65, 1.35, 5.85, 2.5,
        "Tab 1: Executive Dashboard",
        [
            "5 live KPI cards + 6 interactive Plotly charts.",
            "Sidebar filters by State, Store, Category, Department, and Date Range.",
            "Dynamic takeaway banner updating automatically with filters.",
        ],
        accent=BLUE,
    )
    add_card(
        s9, 6.80, 1.35, 5.85, 2.5,
        "Tab 2: Live Next-Week Forecast",
        [
            "Auto-loads latest real history from sales.db for any Store + Item.",
            "Adjust Planned Price, Month, Event Days, SNAP Days, or lag overrides.",
            "Outputs predicted units, revenue, and 16-week history + one-week forecast chart.",
        ],
        accent=EMERALD,
    )
    add_card(
        s9, 0.65, 4.15, 5.85, 2.55,
        "Tab 3: Price & Promotion Simulator",
        [
            "Sweeps price changes from -30% to +20% through Gradient Boosting.",
            "Plots predicted demand & projected revenue curves side by side.",
            "Includes explicit non-causal interpretation notice.",
        ],
        accent=AMBER,
    )
    add_card(
        s9, 6.80, 4.15, 5.85, 2.55,
        "Tab 4: Model Evaluation & Deployment",
        [
            f"Interactive 6-model benchmark, category MAE breakdown, and {meta['test_weeks']}-week chart.",
            "Lightweight 409.7 KB model artifact — live at https://retail-demand-sales-intelligence-platform.streamlit.app/ and locally via run_demo.bat.",
        ],
        accent=SKY,
    )
    set_notes(s9, "Switch to the live Streamlit app at https://retail-demand-sales-intelligence-platform.streamlit.app/ and demonstrate Tabs 1, 2, 3, and 4 live in front of the committee.")

    # --- SLIDE 10: RECOMMENDATIONS & LIMITATIONS ---
    s10 = prs.slides.add_slide(blank_layout)
    s10.background.fill.solid()
    s10.background.fill.fore_color.rgb = LIGHT_BG
    add_header(s10, "09 · Action Plan & Limitations", "Business Recommendations, Scope Limits & Next Steps", 10)

    add_card(
        s10, 0.65, 1.35, 5.85, 5.35,
        "Actionable Business Recommendations",
        [
            "Focus Inventory & Replenishment: Prioritize Foods and top stores (CA_3, CA_1, TX_2); monitor the top 10 items driving 45% of revenue.",
            "Plan for Summer Peak: Increase safety stock ahead of June–September, especially in Foods.",
            "Coordinate Price & Stock: Align inventory before planned price drops since discount weeks see higher unit velocity.",
            "Operationalize Forecast: Use Gradient Boosting as a weekly baseline order quantity, flagging high-variance items for manager review.",
        ],
        accent=EMERALD,
    )
    add_card(
        s10, 6.80, 1.35, 5.85, 5.35,
        "Honest Limitations & Future Work",
        [
            "Item Scope: Covers 105 top-selling items across 10 stores from one retailer; slow-moving items may behave differently.",
            f"Single Holdout Split: Evaluated on one {meta['test_weeks']}-week test window; rolling cross-validation would strengthen confidence.",
            "Untuned Hyperparameters: Models used clean sensible defaults without exhaustive grid search.",
            "Future Work: Expand to long-tail SKUs, add rolling time-series CV, and connect automated weekly restock alerts.",
        ],
        accent=AMBER,
    )
    set_notes(s10, "Summarize actionable recommendations, state limitations transparently, and invite questions from the committee.")

    PPTX_PATH.parent.mkdir(exist_ok=True)
    prs.save(PPTX_PATH)
    print(f"Saved PPTX: {PPTX_PATH} ({len(prs.slides)} slides, {PPTX_PATH.stat().st_size / 1024:.1f} KB)")


def build_html(metrics: dict) -> None:
    meta = metrics["metadata"]
    gb = [m for m in metrics["models"] if m["model"] == "Gradient Boosting"][0]
    rule = [m for m in metrics["models"] if m["model"] == "Rule: same as last week"][0]

    slides_html = f"""
    <!-- Slide 1 -->
    <section class="slide title-slide active">
      <div class="accent-line"></div>
      <div class="tag-pill dark">DEPI GRADUATION PROJECT</div>
      <h1>Retail Demand &amp; Sales Intelligence</h1>
      <p class="subtitle">End-to-End SQL Analytics, Machine Learning Forecasting &amp; Live Interactive Streamlit App</p>
      <div class="meta-banner">
        <div><strong>Track:</strong> Data Science &amp; Analytics</div>
        <div><strong>Scope:</strong> Walmart M5 Top 105 Items &bull; 10 Stores &bull; 3 States (CA, TX, WI) &bull; 277 Weeks (2011–2016)</div>
      </div>
    </section>

    <!-- Slide 2 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">01 &middot; PROBLEM &amp; ARCHITECTURE</span>
        <h2>Business Questions &amp; End-to-End Pipeline</h2>
      </div>
      <div class="grid-2">
        <div class="card border-blue">
          <h3>Core Business Questions</h3>
          <ul>
            <li>What drives revenue across categories, stores, states, and months?</li>
            <li>Can ML predict next week's item-store sales better than "same as last week"?</li>
            <li>How can store managers run live forecasts and price scenarios without code?</li>
          </ul>
        </div>
        <div class="card border-green">
          <h3>Key Engineering Choices</h3>
          <ul>
            <li>Relational SQLite database (<code>sales.db</code>) with foreign-key integrity.</li>
            <li>Strict chronological split (no shuffling) to prevent future data leakage.</li>
            <li>Benchmarked against 3 simple baseline rules before claiming ML value.</li>
          </ul>
        </div>
      </div>
      <div class="card border-sky mt-16">
        <h3>End-to-End Pipeline</h3>
        <div class="pipeline-row">
          <div class="pipe-step"><strong>1. Clean CSVs</strong><span>277 full weeks<br>290,850 rows</span></div>
          <div class="pipe-arrow">&rarr;</div>
          <div class="pipe-step"><strong>2. SQLite DB</strong><span>4 normalized tables<br>with foreign keys</span></div>
          <div class="pipe-arrow">&rarr;</div>
          <div class="pipe-step"><strong>3. Lag Features &amp; ML</strong><span>Gradient Boosting<br>MAE {gb['MAE']:.2f}</span></div>
          <div class="pipe-arrow">&rarr;</div>
          <div class="pipe-step"><strong>4. Live App</strong><span>4-tab Streamlit UI<br>+ HTML Dashboard</span></div>
        </div>
      </div>
    </section>

    <!-- Slide 3 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">02 &middot; DATA &amp; SQL ENGINEERING</span>
        <h2>Dataset Scope, Quality &amp; 4-Table SQLite Schema</h2>
      </div>
      <div class="kpi-row">
        <div class="kpi"><span class="k-lbl">Total Rows</span><span class="k-val blue">290,850</span><span class="k-sub">0 nulls, 0 duplicates</span></div>
        <div class="kpi"><span class="k-lbl">Time Span</span><span class="k-val sky">277 Weeks</span><span class="k-sub">Jan 2011 – May 2016</span></div>
        <div class="kpi"><span class="k-lbl">Product Scope</span><span class="k-val green">105 Items</span><span class="k-sub">Top 15 in 7 depts</span></div>
        <div class="kpi"><span class="k-lbl">Footprint</span><span class="k-val amber">10 Stores</span><span class="k-sub">CA, TX, WI</span></div>
      </div>
      <div class="grid-2 mt-16">
        <div class="card border-blue">
          <h3>SQLite Schema (<code>sales.db</code>)</h3>
          <ul>
            <li><strong>stores:</strong> <code>store_id</code>, <code>state_id</code> (10 stores)</li>
            <li><strong>items:</strong> <code>item_id</code>, <code>dept_id</code>, <code>cat_id</code> (105 items)</li>
            <li><strong>weeks:</strong> <code>wm_yr_wk</code>, <code>week_start</code>, <code>event_days</code>, <code>snap_ca/tx/wi</code></li>
            <li><strong>sales:</strong> <code>units_sold</code>, <code>sell_price</code>, <code>revenue</code> linked by FKs</li>
          </ul>
        </div>
        <div class="card border-amber">
          <h3>Data Quality &amp; Honesty</h3>
          <ul>
            <li>Removed partial first and last weeks (kept 7-day weeks only).</li>
            <li>6.6% of rows (19,190) have no <code>sell_price</code> and 0 units sold — revenue kept NULL.</li>
            <li>~17% of item-store-week rows are zero sales (intermittent demand).</li>
            <li>Kaggle license is "Unknown" — used strictly for coursework.</li>
          </ul>
        </div>
      </div>
    </section>

    <!-- Slide 4 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">03 &middot; REVENUE DRIVERS</span>
        <h2>Executive KPIs &amp; Category / Store Performance</h2>
      </div>
      <div class="kpi-row">
        <div class="kpi"><span class="k-lbl">Total Revenue</span><span class="k-val blue">$22.66M</span><span class="k-sub">277 full weeks</span></div>
        <div class="kpi"><span class="k-lbl">Units Sold</span><span class="k-val green">13.97M</span><span class="k-sub">Total volume</span></div>
        <div class="kpi"><span class="k-lbl">Avg Unit Price</span><span class="k-val sky">$1.62</span><span class="k-sub">Weighted average</span></div>
        <div class="kpi"><span class="k-lbl">Avg Units / Week</span><span class="k-val amber">48.0</span><span class="k-sub">Per item-store-week</span></div>
      </div>
      <div class="chart-wrap mt-12">
        <img src="presentation_assets/chart_category_store.png" alt="Category and Store Revenue">
      </div>
    </section>

    <!-- Slide 5 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">04 &middot; PATTERNS &amp; CONCENTRATION</span>
        <h2>Summer Peak Seasonality &amp; Top-10 Concentration</h2>
      </div>
      <div class="chart-wrap">
        <img src="presentation_assets/chart_seasonality_top_items.png" alt="Seasonality and Top 5 Items">
      </div>
      <div class="grid-3 mt-12">
        <div class="card border-green">
          <h3>45% Concentration</h3>
          <p>Top 10 items generate 45% of total revenue (led by <code>FOODS_3_586</code> at $1.48M).</p>
        </div>
        <div class="card border-blue">
          <h3>Jun–Sep Peak</h3>
          <p>Average demand climbs to 51–54 units/week (peaking in August at 53.8) vs 45 in Dec–Jan.</p>
        </div>
        <div class="card border-amber">
          <h3>Discount Lift</h3>
          <p>Weeks with &gt;2% price drop average 62.8 units vs 49.4 in normal weeks (observed correlation).</p>
        </div>
      </div>
    </section>

    <!-- Slide 6 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">05 &middot; FORECASTING DESIGN</span>
        <h2>Feature Engineering &amp; Chronological Split</h2>
      </div>
      <div class="grid-2">
        <div class="card border-blue">
          <h3>Date-Aligned Lag Features</h3>
          <ul>
            <li>Date-aligned lags (<code>1, 2, 3, 52</code> weeks) and 4-week rolling mean (<code>mean4</code>).</li>
            <li>Calendar &amp; promo features: <code>week_of_year</code>, <code>month</code>, <code>event_days</code>, <code>snap_days</code>, planned <code>sell_price</code>.</li>
            <li>Target week's actual sales never used as input.</li>
          </ul>
        </div>
        <div class="card border-green">
          <h3>Chronological Holdout Split</h3>
          <ul>
            <li><strong>Train:</strong> {meta['train_rows']:,} rows ({meta['train_start']} to {meta['train_end']})</li>
            <li><strong>Test:</strong> {meta['test_rows']:,} rows — {meta['test_weeks']} weeks ({meta['test_start']} to {meta['test_end']})</li>
            <li>All 3 rules &amp; 3 ML models scored on identical test rows.</li>
          </ul>
        </div>
      </div>
      <div class="card border-amber mt-16">
        <h3>Why Benchmark Against Simple Rules?</h3>
        <p>R<sup>2</sup> looks high (~0.90) due to large volume differences across items and stores. Comparing MAE and RMSE against "Same as Last Week" and "4-Week Average" is the fair test of real predictive gain.</p>
      </div>
    </section>

    <!-- Slide 7 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">06 &middot; MODEL EVALUATION</span>
        <h2>Gradient Boosting Wins Across Every Category</h2>
      </div>
      <div class="kpi-row">
        <div class="kpi"><span class="k-lbl">Best Model</span><span class="k-val blue">Grad Boosting</span><span class="k-sub">HistGradientBoosting</span></div>
        <div class="kpi"><span class="k-lbl">Test MAE</span><span class="k-val green">{gb['MAE']:.2f}</span><span class="k-sub">{meta['mae_improvement_pct']}% lower vs {rule['MAE']:.2f} rule</span></div>
        <div class="kpi"><span class="k-lbl">Test RMSE</span><span class="k-val sky">{gb['RMSE']:.2f}</span><span class="k-sub">{meta['rmse_improvement_pct']}% lower vs {rule['RMSE']:.2f} rule</span></div>
        <div class="kpi"><span class="k-lbl">Test R2</span><span class="k-val amber">{gb['R2']:.3f}</span><span class="k-sub">Avg test units: {meta['test_mean_units']}</span></div>
      </div>
      <div class="chart-wrap mt-12">
        <img src="presentation_assets/chart_model_benchmark.png" alt="Model Benchmark">
      </div>
    </section>

    <!-- Slide 8 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">07 &middot; HOLDOUT TRACKING</span>
        <h2>{meta['test_weeks']}-Week Test Period: Actual vs Predicted Weekly Units</h2>
      </div>
      <div class="chart-wrap">
        <img src="presentation_assets/chart_actual_vs_pred.png" alt="Actual vs Predicted">
      </div>
      <div class="card border-blue mt-12">
        <h3>Honest Assessment</h3>
        <p>The gain over "same as last week" is real and consistent across Foods, Household, and Hobbies, though ~12 units average error remains per item-store-week. Best used as a baseline replenishment guide with human review on volatile items.</p>
      </div>
    </section>

    <!-- Slide 9 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">08 &middot; LIVE APPLICATION DEMO</span>
        <h2>Interactive Streamlit App (Local &amp; Cloud-Ready)</h2>
      </div>
      <div class="grid-2">
        <div class="card border-blue">
          <h3>Tab 1: Executive Dashboard</h3>
          <p>5 live KPI cards, 6 interactive Plotly charts, sidebar filters (State, Store, Category, Dept, Date), and dynamic takeaway insights.</p>
        </div>
        <div class="card border-green">
          <h3>Tab 2: Live Next-Week Forecast</h3>
          <p>Auto-loads latest item-store history from <code>sales.db</code>, adjusts planned price/events/lags, and plots 16-week history + live forecast.</p>
        </div>
        <div class="card border-amber">
          <h3>Tab 3: Price &amp; Promotion Simulator</h3>
          <p>Sweeps -30% to +20% price changes through Gradient Boosting to visualize demand &amp; revenue curves with an honest non-causal note.</p>
        </div>
        <div class="card border-sky">
          <h3>Tab 4: Model Evaluation</h3>
          <p>Full 6-model benchmark, category MAE reduction, and {meta['test_weeks']}-week holdout tracking — backed by a 409.7 KB artifact ready for Streamlit Cloud.</p>
        </div>
      </div>
      <div class="demo-cta mt-16">
        <span>Live Demo: <code>https://retail-demand-sales-intelligence-platform.streamlit.app/</code></span>
        <a href="https://retail-demand-sales-intelligence-platform.streamlit.app/" target="_blank" class="btn-primary">Open Live Streamlit App &rarr;</a>
      </div>
    </section>

    <!-- Slide 10 -->
    <section class="slide">
      <div class="slide-head">
        <span class="tag-pill">09 &middot; ACTION PLAN &amp; LIMITATIONS</span>
        <h2>Recommendations, Scope Limits &amp; Next Steps</h2>
      </div>
      <div class="grid-2">
        <div class="card border-green">
          <h3>Actionable Recommendations</h3>
          <ul>
            <li><strong>Focus Inventory:</strong> Prioritize Foods and top stores (CA_3, CA_1, TX_2); track the top 10 items driving 45% of revenue.</li>
            <li><strong>Summer Readiness:</strong> Increase safety stock ahead of June–September peak demand.</li>
            <li><strong>Price + Stock Sync:</strong> Align inventory before planned price drops.</li>
            <li><strong>Weekly Replenishment:</strong> Use Gradient Boosting as a baseline order quantity with human review on volatile SKUs.</li>
          </ul>
        </div>
        <div class="card border-amber">
          <h3>Honest Limitations &amp; Next Steps</h3>
          <ul>
            <li><strong>Item Scope:</strong> 105 top-selling items from 10 stores (Walmart M5); slow movers may differ.</li>
            <li><strong>Single Split:</strong> One {meta['test_weeks']}-week chronological holdout; rolling CV is the next upgrade.</li>
            <li><strong>Default Tuning:</strong> Sensible parameters used without exhaustive grid search.</li>
            <li><strong>Next Steps:</strong> Deploy to Streamlit Community Cloud and extend to long-tail SKUs.</li>
          </ul>
        </div>
      </div>
    </section>
    """

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Retail Demand &amp; Sales Intelligence — Presentation</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #1C1917;
    color: #1C1917;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 16px;
  }}
  .deck-shell {{
    width: 100%;
    max-width: 1180px;
    aspect-ratio: 16 / 9;
    background: #FAFAF9;
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 24px 60px rgba(0,0,0,0.40);
    position: relative;
    display: flex;
    flex-direction: column;
  }}
  .slide {{
    display: none;
    flex: 1;
    padding: 28px 40px 60px 40px;
    flex-direction: column;
    justify-content: flex-start;
    border-top: 4px solid #1D4ED8;
    overflow: hidden;
  }}
  .slide.active {{ display: flex; }}
  .title-slide {{
    background: #1C1917;
    color: #FAFAF9;
    justify-content: center;
    border-top: none;
    padding: 56px 64px;
  }}
  .accent-line {{ width: 72px; height: 4px; background: #1D4ED8; border-radius: 2px; margin-bottom: 20px; }}
  .title-slide h1 {{ font-size: 44px; font-weight: 600; line-height: 1.15; margin-bottom: 16px; color: #FAFAF9; }}
  .subtitle {{ font-size: 19px; color: #A8A29E; margin-bottom: 40px; max-width: 850px; }}
  .meta-banner {{
    background: #292524;
    border: 1px solid rgba(250, 250, 249, 0.10);
    border-radius: 12px;
    padding: 16px 24px;
    color: #E7E5E4;
    font-size: 15px;
    line-height: 1.7;
  }}
  .meta-banner strong {{ color: #93C5FD; font-weight: 600; }}
  .slide-head {{ margin-bottom: 16px; }}
  .tag-pill {{
    display: inline-block;
    font-size: 12px;
    font-weight: 500;
    color: #1D4ED8;
    margin-bottom: 4px;
  }}
  .tag-pill.dark {{ color: #93C5FD; }}
  h2 {{ font-size: 24px; color: #1C1917; font-weight: 600; }}
  h3 {{ font-size: 15px; color: #1C1917; font-weight: 600; margin-bottom: 8px; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .grid-3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; }}
  .kpi-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }}
  .kpi {{
    background: #FFFFFF;
    border: 1px solid rgba(28, 25, 23, 0.10);
    border-radius: 12px;
    padding: 16px;
    display: flex;
    flex-direction: column;
  }}
  .k-lbl {{ font-size: 12px; font-weight: 500; color: #78716C; }}
  .k-val {{ font-size: 26px; font-weight: 600; font-variant-numeric: tabular-nums; margin: 4px 0; color: #1C1917; }}
  .k-val.blue {{ color: #1D4ED8; }}
  .k-val.green {{ color: #15803D; }}
  .k-val.sky {{ color: #0369A1; }}
  .k-val.amber {{ color: #B45309; }}
  .k-sub {{ font-size: 12px; color: #57534E; }}
  .card {{
    background: #FFFFFF;
    border: 1px solid rgba(28, 25, 23, 0.10);
    border-radius: 12px;
    padding: 16px 20px;
  }}
  .card.border-green, .card.border-amber, .card.border-sky {{ border-color: rgba(28, 25, 23, 0.10); }}
  .card ul {{ padding-left: 18px; color: #57534E; font-size: 14px; line-height: 1.55; }}
  .card li {{ margin-bottom: 6px; }}
  .card p {{ color: #57534E; font-size: 14px; line-height: 1.55; }}
  code {{ background: #F5F5F4; color: #1C1917; padding: 2px 6px; border-radius: 4px; font-size: 13px; }}
  .chart-wrap {{
    background: #FFFFFF;
    border: 1px solid rgba(28, 25, 23, 0.10);
    border-radius: 12px;
    padding: 12px;
    display: flex;
    justify-content: center;
    align-items: center;
  }}
  .chart-wrap img {{ max-width: 100%; max-height: 295px; object-fit: contain; }}
  .pipeline-row {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; }}
  .pipe-step {{
    flex: 1;
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 12px;
    text-align: center;
    font-size: 13px;
  }}
  .pipe-step strong {{ display: block; color: #2563EB; margin-bottom: 4px; font-size: 14px; }}
  .pipe-arrow {{ font-size: 22px; color: #64748B; font-weight: bold; }}
  .demo-cta {{
    background: #EFF6FF;
    border: 1px solid #BFDBFE;
    border-radius: 10px;
    padding: 14px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 15px;
    font-weight: 600;
    color: #1E3A8A;
  }}
  .btn-primary {{
    background: #2563EB;
    color: #FFFFFF;
    text-decoration: none;
    padding: 10px 18px;
    border-radius: 8px;
    font-size: 14px;
    font-weight: 600;
  }}
  .btn-primary:hover {{ background: #1D4ED8; }}
  .mt-12 {{ margin-top: 12px; }}
  .mt-16 {{ margin-top: 16px; }}
  .nav-bar {{
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 44px;
    background: rgba(255,255,255,0.94);
    border-top: 1px solid #E2E8F0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 24px;
    font-size: 13px;
    color: #475569;
  }}
  .nav-controls {{ display: flex; align-items: center; gap: 10px; }}
  .nav-btn {{
    background: #0F172A;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 13px;
    cursor: pointer;
  }}
  .nav-btn:disabled {{ background: #CBD5E1; color: #64748B; cursor: not-allowed; }}
</style>
</head>
<body>
  <div class="deck-shell">
    {slides_html}
    <div class="nav-bar">
      <span>DEPI Graduation Project &mdash; Retail Demand &amp; Sales Intelligence</span>
      <div class="nav-controls">
        <button id="prevBtn" class="nav-btn" onclick="changeSlide(-1)">&larr; Prev</button>
        <span id="slideCounter">1 / 10</span>
        <button id="nextBtn" class="nav-btn" onclick="changeSlide(1)">Next &rarr;</button>
      </div>
    </div>
  </div>
  <script>
    const slides = Array.from(document.querySelectorAll('.slide'));
    let idx = 0;
    function render() {{
      slides.forEach((s, i) => s.classList.toggle('active', i === idx));
      document.getElementById('slideCounter').textContent = `${{idx + 1}} / ${{slides.length}}`;
      document.getElementById('prevBtn').disabled = idx === 0;
      document.getElementById('nextBtn').disabled = idx === slides.length - 1;
    }}
    function changeSlide(delta) {{
      const next = idx + delta;
      if (next >= 0 && next < slides.length) {{
        idx = next;
        render();
      }}
    }}
    document.addEventListener('keydown', (e) => {{
      if (e.key === 'ArrowRight' || e.key === ' ') changeSlide(1);
      if (e.key === 'ArrowLeft') changeSlide(-1);
    }});
    render();
  </script>
</body>
</html>
"""
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"Saved HTML: {HTML_PATH} ({HTML_PATH.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    df, metrics, weekly_eval = load_data()
    chart_paths = generate_charts(df, metrics, weekly_eval)
    build_pptx(chart_paths, metrics)
    build_html(metrics)


if __name__ == "__main__":
    main()
