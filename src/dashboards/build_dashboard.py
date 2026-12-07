"""
Builds the AI/BI (Lakeview) dashboard "Applebee's Register Risk" as code.

    python src/dashboards/build_dashboard.py      ->  src/dashboards/register_risk.lvdash.json

The dashboard is deployed with the rest of the bundle (resources/dashboards/register_risk_dashboard.yml).
Every dataset reads the gold tables only (datasets.py). Six pages, each answering one question in plain words:
  1 Overview      Where is money leaking, and how much?
  2 Restaurants   Which restaurant do we review first?
  3 Review cases  Who do we review, and why? (anonymous case IDs + the receipts behind each case)
  4 Deep dive     What kind of problem is it? (any restaurant; opens on Munster)
  5 Trust         Can we trust the score and the data?
  6 Monday Review Which three restaurants would we have reviewed?
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datasets import DATASETS  # noqa: E402

BLUE, GRAY, LIGHT, DARK = "#2A78D6", "#888780", "#BDBBB3", "#52514E"
USD = {"type": "number-currency", "currencyCode": "USD", "abbreviation": "compact", "decimalPlaces": {"type": "max", "places": 2}}
USD0 = {"type": "number-currency", "currencyCode": "USD", "abbreviation": "none", "decimalPlaces": {"type": "exact", "places": 0}}
PCT = {"type": "number-percent", "decimalPlaces": {"type": "max", "places": 2}}
PCT1 = {"type": "number-percent", "decimalPlaces": {"type": "max", "places": 1}}
NUM = {"type": "number-plain", "abbreviation": "compact", "decimalPlaces": {"type": "max", "places": 2}}
INT = {"type": "number-plain", "abbreviation": "none", "decimalPlaces": {"type": "exact", "places": 0}}
X2 = {"type": "number-plain", "abbreviation": "none", "decimalPlaces": {"type": "max", "places": 2}}

_n = [0]


def uid(prefix):
    _n[0] += 1
    return f"{prefix}_{_n[0]:03d}"


def frame(title, desc=None):
    f = {"showTitle": True, "title": title}
    if desc:
        f.update({"showDescription": True, "description": desc})
    return f


def text(lines, x, y, w, h):
    lines = lines if isinstance(lines, list) else [lines]
    md = []
    for i, l in enumerate(lines):
        if l.startswith("# "):
            l = "#" + l          # page titles as h2, the body stays normal size
        md.append(l + "\n")
        if i < len(lines) - 1:
            md.append("\n")       # blank line = new paragraph
    return {"widget": {"name": uid("text"), "multilineTextboxSpec": {"lines": md}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


def field(col, agg=None):
    if agg:
        return {"name": f"{agg.lower()}({col})", "expression": f"{agg.upper()}(`{col}`)"}
    return {"name": col, "expression": f"`{col}`"}


def query(ds, fields, disaggregated=True, name="main_query"):
    return {"name": name, "query": {"datasetName": ds, "fields": fields, "disaggregated": disaggregated}}


def counter(ds, col, title, fmt, x, y, w=1, h=3, desc=None, agg=None):
    f = field(col, agg)
    return {"widget": {"name": uid("kpi"), "queries": [query(ds, [f], disaggregated=agg is None)],
                       "spec": {"version": 2, "widgetType": "counter",
                                "encodings": {"value": {"fieldName": f["name"], "displayName": title, "format": fmt}},
                                "frame": frame(title, desc)}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


def cat_colors(mapping):
    return {"type": "categorical", "mappings": [{"value": k, "color": v} for k, v in mapping.items()]}


def bar(ds, cat, val, title, x, y, w, h, desc=None, horizontal=True, color=None, color_map=None, fmt=USD,
        cat_title=None, val_title=None, sort="value", stacked=True, single_color=BLUE, color_title=None, agg="sum"):
    vf = field(val, agg)
    fields = [field(cat), vf] + ([field(color)] if color else [])
    cat_enc = {"fieldName": cat, "scale": {"type": "categorical"}, "displayName": cat_title or cat}
    if sort == "value":
        cat_enc["scale"]["sort"] = {"by": "y-reverse" if not horizontal else "x-reverse"}
    val_enc = {"fieldName": vf["name"], "scale": {"type": "quantitative"}, "displayName": val_title or val, "format": fmt}
    enc = {"x": val_enc, "y": cat_enc} if horizontal else {"x": cat_enc, "y": val_enc}
    if color:
        enc["color"] = {"fieldName": color, "scale": cat_colors(color_map) if color_map else {"type": "categorical"},
                        "displayName": color_title or color}
    else:
        enc["color"] = {"value": single_color}
    spec = {"version": 3, "widgetType": "bar", "encodings": enc, "frame": frame(title, desc)}
    if color and not stacked:
        spec["mark"] = {"layout": "group"}
    return {"widget": {"name": uid("bar"), "queries": [query(ds, fields, disaggregated=False)], "spec": spec},
            "position": {"x": x, "y": y, "width": w, "height": h}}


def line(ds, xcol, ycol, title, x, y, w, h, desc=None, color=None, color_map=None, fmt=PCT, temporal=True, y_title=None, x_title=None, color_title=None):
    fields = [field(xcol), field(ycol)] + ([field(color)] if color else [])
    enc = {"x": {"fieldName": xcol, "scale": {"type": "temporal" if temporal else "categorical"}, "displayName": x_title or xcol},
           "y": {"fieldName": ycol, "scale": {"type": "quantitative"}, "displayName": y_title or ycol, "format": fmt}}
    if color:
        enc["color"] = {"fieldName": color, "scale": cat_colors(color_map) if color_map else {"type": "categorical"}, "displayName": color_title or color}
    else:
        enc["color"] = {"value": BLUE}
    return {"widget": {"name": uid("line"), "queries": [query(ds, fields)],
                       "spec": {"version": 3, "widgetType": "line", "encodings": enc, "frame": frame(title, desc)}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


def scatter(ds, xcol, ycol, title, x, y, w, h, desc=None, x_title=None, y_title=None, label=None):
    fields = [field(xcol), field(ycol)] + ([field(label)] if label else [])
    enc = {"x": {"fieldName": xcol, "scale": {"type": "quantitative"}, "displayName": x_title or xcol, "format": X2},
           "y": {"fieldName": ycol, "scale": {"type": "quantitative"}, "displayName": y_title or ycol, "format": X2},
           "color": {"value": BLUE}}
    if label:
        enc["tooltip"] = {"fieldName": label, "displayName": label}
    return {"widget": {"name": uid("scatter"), "queries": [query(ds, fields)],
                       "spec": {"version": 3, "widgetType": "scatter", "encodings": enc, "frame": frame(title, desc)}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


TYPES = {"string": ("string", "string"), "int": ("integer", "number"), "float": ("float", "number"), "date": ("date", "datetime")}


def table(ds, cols, title, x, y, w, h, desc=None, per_page=25):
    """cols: list of (field, title, kind, number_format) ; kind in string/int/float/date."""
    fields, columns = [], []
    for i, (col, ttl, kind, numfmt) in enumerate(cols):
        fields.append(field(col))
        t, disp = TYPES[kind]
        c = {"fieldName": col, "booleanValues": ["false", "true"], "imageUrlTemplate": "{{ @ }}", "imageTitleTemplate": "{{ @ }}",
             "imageWidth": "", "imageHeight": "", "linkUrlTemplate": "{{ @ }}", "linkTextTemplate": "{{ @ }}",
             "linkTitleTemplate": "{{ @ }}", "linkOpenInNewTab": True, "type": t, "displayAs": disp, "visible": True,
             "order": 100000 + i, "title": ttl, "allowSearch": kind == "string", "alignContent": "left" if kind == "string" else "right",
             "allowHTML": False, "highlightLinks": False, "useMonospaceFont": False, "preserveWhitespace": False,
             "displayName": col}
        if numfmt:
            c["numberFormat"] = numfmt
        if kind == "date":
            c["dateTimeFormat"] = "YYYY-MM-DD"
        columns.append(c)
    spec = {"version": 1, "widgetType": "table",
            "encodings": {"columns": columns},
            "invisibleColumns": [], "allowHTMLByDefault": False, "itemsPerPage": per_page, "paginationSize": "default",
            "condensed": True, "withRowNumber": False, "frame": frame(title, desc)}
    return {"widget": {"name": uid("table"), "queries": [query(ds, fields)], "spec": spec},
            "position": {"x": x, "y": y, "width": w, "height": h}}


def filt(kind, col, title, datasets, x, y, w=2, h=2, default=None, desc=None):
    queries, enc = [], []
    for ds in datasets:
        qn = f"filter_{ds}_{col}"
        queries.append(query(ds, [field(col)], disaggregated=False, name=qn))
        enc.append({"fieldName": col, "displayName": title, "queryName": qn})
    spec = {"version": 2, "widgetType": kind, "encodings": {"fields": enc}, "frame": frame(title, desc)}
    if default is not None:
        spec["selection"] = {"defaultSelection": {"values": {"dataType": "STRING", "values": [{"value": v} for v in default]}}}
    return {"widget": {"name": uid("filter"), "queries": queries, "spec": spec},
            "position": {"x": x, "y": y, "width": w, "height": h}}


LEVERS = {"Voids": BLUE, "Discounts": GRAY, "Comped receipts": LIGHT}
TIERS = {"Review first": BLUE, "Watch": GRAY, "Normal": LIGHT}
PCT3 = {"type": "number-plain", "abbreviation": "none", "decimalPlaces": {"type": "exact", "places": 3}}

# ---------------------------------------------------------------- page 1: overview
p1 = [
    text(["# Where is money leaking at the register?",
          "RMH Applebee's · **127 restaurants · Apr 28 – Aug 20, 2026 (115 days) · 2.1 million receipts**. "
          "Voids, discounts, comps and walkouts all have an honest use and a theft version. This dashboard does not accuse anyone: "
          "it ranks **where** and **who** a manager should review first, and shows the receipts behind every flag."], 0, 0, 6, 2),
    counter("kpis", "excess_total", "$ above the chain median", USD, 0, 2, desc="Voids, discounts, comps · 115 days"),
    counter("kpis", "excess_annualized", "Same gap, per year", USD, 1, 2, desc="Scaled to 365 days"),
    counter("kpis", "top10_share", "In just 10 restaurants", PCT1, 2, 2, desc="Share of the gap, 10 of 127"),
    counter("kpis", "review_first", "Employees to review first", INT, 3, 2, desc="Out of 2,516 compared"),
    counter("kpis", "receipts", "Receipts analysed", NUM, 4, 2, desc="115 days, 127 restaurants"),
    counter("kpis", "pct_balanced", "Balance to the cent (%)", PCT3, 5, 2, desc="Data we can trust"),
    bar("excess_by_store_lever", "store_name", "amount", "The 15 restaurants with the most dollars above the chain median",
        0, 5, 4, 9, desc="Stacked by lever. A restaurant at the median rate adds $0. Start reviews at the top.",
        color="lever", color_map=LEVERS, cat_title="Restaurant", val_title="Dollars above the chain median", color_title="Lever"),
    bar("excess_by_lever", "lever", "amount", "Where the gap comes from", 4, 5, 2, 5,
        desc="Discounts are the biggest lever: more than half of the gap",
        color="lever", color_map=LEVERS, cat_title="Lever", val_title="Dollars above the median", color_title="Lever"),
    text(["### How to read \"dollars above the median\"",
          "Take a restaurant's void rate (voids ÷ sales), subtract the rate of the median restaurant, and multiply by its sales. "
          "Same for discounts and comped receipts. It is **the size of the gap worth reviewing, not proven theft**: "
          "promotions, service recovery and honest mistakes are inside it too."], 4, 10, 2, 4),
    line("daily_chain", "dt", "void_rate", "Every day the chain voids about the same share of sales: the risk is not about when",
         0, 14, 3, 6, desc="Chain void $ ÷ gross sales per business day", y_title="Void rate", x_title="Business day"),
    line("daily_chain", "dt", "discount_rate", "Discount rate per day (July spikes = promotions)",
         3, 14, 3, 6, desc="Chain discount $ ÷ gross sales per business day", y_title="Discount rate", x_title="Business day"),
    text(["### Where to go next",
          "**2 · Restaurants**: which restaurant to start with · **3 · Review cases**: who to review and the receipts behind each case · "
          "**4 · Deep dive**: what kind of problem a restaurant has (opens on Munster) · **5 · Can we trust it?**: how we checked the score and the data. "
          "Every number on these pages comes from the gold tables of our Databricks pipeline and refreshes with every run."], 0, 20, 6, 2),
]

# ---------------------------------------------------------------- page 2: restaurants
p2 = [
    text(["# Which restaurant do we review first?",
          "All 127 restaurants ranked by **dollars above the chain median**. The ×-columns compare each restaurant with the median one "
          "(2.0× = twice the typical rate). **Pattern** says what kind of void problem it looks like (see page 4)."], 0, 0, 6, 2),
    filt("filter-multi-select", "store_name", "Restaurant", ["stores"], 0, 2, 2, 2),
    table("stores", [
        ("excess_rank", "#", "int", "0"),
        ("store_name", "Restaurant", "string", None),
        ("excess_total_amount", "$ above median (115 d)", "float", "$0,0"),
        ("annualized_excess", "$ per year", "float", "$0,0"),
        ("excess_per_1k_sales", "$ per $1K sales", "float", "$0.00"),
        ("risk_score", "Risk score (0–100)", "float", "0.0"),
        ("void_vs_chain", "Voids ×", "float", "0.00"),
        ("discount_vs_chain", "Discounts ×", "float", "0.00"),
        ("walkout_vs_chain", "Walkouts ×", "float", "0.00"),
        ("comp_vs_chain", "Comps ×", "float", "0.00"),
        ("n_review_first", "Review-first staff", "int", "0"),
        ("n_watch", "Watch staff", "int", "0"),
        ("void_pattern", "Pattern", "string", None),
    ], "Restaurant ranking", 0, 4, 6, 11, desc="Sort any column. Risk score = average percentile on 5 signals (void, discount, walkout, comp, card tips over the bill)."),
    scatter("stores", "void_vs_chain", "discount_vs_chain", "Two kinds of risky restaurant", 0, 15, 3, 8,
            desc="Far right = extreme on voids (Munster, 2.9×). Top = heavy on discounts (Ireland Road). Top-right = high on both.",
            x_title="Voids × chain median", y_title="Discounts × chain median", label="store_name"),
    bar("store_review_first", "store_name", "n_review_first", "The 15 restaurants with the most review-first employees", 3, 15, 3, 8,
        desc="Employees counted at the restaurant where they rang most of their sales", fmt=INT,
        cat_title="Restaurant", val_title="Review-first employees"),
]

# ---------------------------------------------------------------- page 3: review cases
p3 = [
    text(["# Who do we review, and why?",
          "**106 employees are 'review first'**: in the top 10% on 3 or more of 5 signals at once (by chance we'd expect ~22). "
          "181 more are on 'watch' (2 signals). Each case has an **anonymous ID**, the reason in plain words and the receipts to open first. "
          "A case is a reason to look, **never a verdict**."], 0, 0, 6, 2),
    filt("filter-single-select", "risk_tier", "Tier", ["cases", "case_receipts"], 0, 2, 2, 2, default=["review first"]),
    filt("filter-multi-select", "store_name", "Restaurant", ["cases"], 2, 2, 2, 2),
    filt("filter-single-select", "case_id", "Case (pick one to see its receipts)", ["case_receipts"], 4, 2, 2, 2, default=["C-001"]),
    counter("cases", "case_id", "Cases", INT, 0, 4, desc="Matching the filters", agg="count"),
    counter("cases", "excess_total_amount", "$ above the median", USD, 1, 4, desc="Voids + discounts, these cases", agg="sum"),
    counter("cases", "risk_score", "Average risk score", X2, 2, 4, desc="50 = typical employee", agg="avg"),
    bar("tier_compare", "signal", "rate", "Review-first employees vs everyone else", 3, 4, 3, 6,
        desc="Average rates. Walkouts are 7.6× the rest; voids 2.6×; discounts 2.5×. Yet they ring only 2.9% of chain sales.",
        horizontal=False, color="grp", color_map={"Review first": BLUE, "Everyone else": LIGHT}, fmt=PCT, stacked=False,
        cat_title="Signal", val_title="Average rate", sort=None, color_title="Group"),
    text(["### How a case is built",
          "Each employee gets a rate for 5 signals (voids and discounts ÷ sales; walkouts, comps ÷ receipts; card tips larger than the bill ÷ card payments). "
          "Rates, not totals, so busy servers don't look risky for being busy. Only employees with $5K+ in sales and 50+ card payments are compared (2,516)."],
         0, 7, 3, 3),
    table("cases", [
        ("case_id", "Case", "string", None),
        ("store_name", "Main restaurant", "string", None),
        ("risk_tier", "Tier", "string", None),
        ("risk_score", "Score", "float", "0.0"),
        ("why_flagged", "Why flagged (top-10% signals, strongest first)", "string", None),
        ("excess_total_amount", "$ above median", "float", "$0,0"),
        ("void_vs_median", "Voids ×", "float", "0.00"),
        ("discount_vs_median", "Discounts ×", "float", "0.00"),
        ("n_walkout_receipts", "Walkouts", "int", "0"),
        ("n_comped_receipts", "Comped receipts", "int", "0"),
        ("gross_sales", "Sales rung", "float", "$0,0"),
        ("hr_status", "HR status today", "string", None),
    ], "Review cases", 0, 10, 6, 10, desc="Anonymous case IDs: no names or employee IDs are shown. Sorted by rank (C-001 = highest)."),
    table("case_receipts", [
        ("case_id", "Case", "string", None),
        ("evidence", "Evidence", "string", None),
        ("evidence_rank", "#", "int", "0"),
        ("dt", "Business day", "date", None),
        ("store_name", "Restaurant", "string", None),
        ("check_id", "Receipt #", "int", "0"),
        ("opened_at", "Opened", "string", None),
        ("amount", "Amount", "float", "$0,0.00"),
        ("detail", "Reason / discount", "string", None),
        ("approval", "Approved by", "string", None),
        ("receipt_amount_paid", "Receipt paid", "float", "$0,0.00"),
        ("receipt_cash_paid", "Paid in cash", "float", "$0,0.00"),
    ], "Receipts to open first for the selected case", 0, 20, 6, 9,
        desc="The employee's 3 largest voids, discounts, walkouts and fully comped receipts. Business day + restaurant + receipt # find the original in the POS."),
]

# ---------------------------------------------------------------- page 4: deep dive
DEEP = ["void_profile", "void_reasons", "store_monthly"]
p4 = [
    text(["# What kind of problem does this restaurant have?",
          "Opens on **Munster**, the chain's biggest void outlier (2.9× the median, every month). Pick any restaurant. "
          "The question is **who** drives the voids: a few people, one approving manager, or the whole staff (a process problem)?"], 0, 0, 6, 2),
    filt("filter-single-select", "store_name", "Restaurant", DEEP, 0, 2, 2, 2, default=["Munster"]),
    table("void_profile", [("void_pattern", "What the pattern says", "string", None), ("top_void_reason_label", "Top void reason", "string", None)],
          "Reading", 2, 2, 4, 3),
    counter("void_profile", "void_rate", "Void rate", PCT, 0, 5, desc="Voided $ ÷ sales", agg="avg"),
    counter("void_profile", "void_vs_chain", "× the median restaurant", X2, 1, 5, desc="Median = 1.0", agg="avg"),
    counter("void_profile", "void_lines_per_100_receipts", "Voided lines / 100 receipts", X2, 2, 5, desc="Median: 7.6", agg="avg"),
    counter("void_profile", "top3_employee_share", "Voided by its top 3 people", PCT1, 3, 5, desc="Median: 33%", agg="avg"),
    counter("void_profile", "pct_self_approved", "Void $ self-approved", PCT1, 4, 5, desc="Median: 0%", agg="avg"),
    counter("void_profile", "cash_share_void_receipts", "Cash on void receipts", PCT1, 5, 5, desc="vs other receipts: below", agg="avg"),
    line("store_monthly", "month", "void_rate", "Void rate by month: this restaurant vs the rest of the chain", 0, 8, 3, 7,
         color="series", color_map={"This restaurant": BLUE, "Rest of chain": LIGHT}, y_title="Void rate", x_title="Month", color_title="Series"),
    bar("void_reasons", "void_reason", "share", "Why it voids: share of void $ by reason, vs the chain", 3, 8, 3, 7,
        color="share_type", color_map={"This restaurant": BLUE, "Chain": LIGHT}, fmt=PCT1, stacked=False,
        cat_title="Void reason", val_title="Share of void $", color_title="Compared with"),
    text(["### What we read in Munster",
          "Munster voids **3.6× more lines per receipt** than the median restaurant, every month. But the voids are **spread across 29 people** "
          "(its top 3 ring 25%, below the 33% of a typical restaurant), **none are self-approved**, and cash is no higher on void receipts. "
          "The extra voids are 'customer changed' and \"86'd item\" (out of stock). **Recommendation: an order-entry and stock process review, "
          "not an investigation of one person.** Watch out: this store effect also pushes 8 of its staff into 'review first'."], 0, 15, 6, 3),
    table("void_profile", [
        ("store_name", "Restaurant", "string", None),
        ("void_rate_pct", "Void rate (%)", "float", "0.00"),
        ("void_vs_chain", "× median", "float", "0.00"),
        ("void_lines_per_100_receipts", "Lines / 100 receipts", "float", "0.0"),
        ("top3_share_pct", "Top 3 people (%)", "float", "0.0"),
        ("top_approver_pct", "Top approver (%)", "float", "0.0"),
        ("self_approved_pct", "Self-approved (%)", "float", "0.0"),
        ("cash_void_pct", "Cash, void receipts (%)", "float", "0.0"),
        ("cash_other_pct", "Cash, other receipts (%)", "float", "0.0"),
    ], "Void profile of the selected restaurant", 0, 18, 6, 3),
]

# ---------------------------------------------------------------- page 5: trust
p5 = [
    text(["# Can we trust it?",
          "There are **no fraud labels** in the data, so we test the score against the closest outside fact we have: **who later left the company** "
          "(HR marks them 'Deleted'). If the score picks up something real, flagged employees should leave more often. Then we show the data checks behind every number."], 0, 0, 6, 2),
    bar("sanity_tier", "cohort", "pct_left", "Review-first employees left the company 1.5× as often", 0, 2, 3, 6,
        desc="Share of each tier marked 'Deleted' in HR. Review first 35.8% vs 24.0% of everyone else (Fisher exact test p = 0.008).",
        horizontal=False, color="cohort", color_map=TIERS, fmt=PCT1, cat_title="Risk tier", val_title="Share who left", sort="value", color_title="Tier"),
    bar("sanity_signal", "signal", "lift", "Voids and walkouts carry the signal; discounts, comps and tips don't", 3, 2, 3, 6,
        desc="How much more often the top 10% on each signal left, vs the other 90% (1.0 = no difference).",
        fmt=X2, cat_title="Signal", val_title="× more likely to have left", color="reading",
        color_map={"Carries the signal": BLUE, "No clear difference": LIGHT}, color_title="Reading"),
    text(["### What this tells us, honestly",
          "The **tier** (top 10% on several signals) works: flagged people left 1.5× as often, 1.9× when they are top 10% on both voids and walkouts. "
          "The **average score** does not separate on its own, because discounts, comps and big tips are mostly honest (promotions, service recovery). "
          "**Next version of the score: weight voids and walkouts more.** Leaving a job is not misconduct; this is a confidence check, not proof."], 0, 8, 6, 2),
    counter("quality_kpis", "clean_receipts", "Clean receipts", NUM, 0, 10, desc="Raw − exact copies"),
    counter("quality_kpis", "copies_removed", "Exact copies removed", INT, 1, 10, desc="The only rows deleted"),
    counter("quality_kpis", "unreconciled", "Receipts lost", INT, 2, 10, desc="Bronze = silver + copies"),
    counter("quality_kpis", "pct_balanced", "Balance to the cent (%)", PCT3, 3, 10, desc="Money identity holds"),
    counter("quality_kpis", "pct_flagged", "Flagged and kept (%)", X2, 4, 10, desc="Odd receipts = evidence"),
    counter("quality_kpis", "gate_last_run", "Quality gate, last run", {"type": "plain"}, 5, 10, desc="Checks passed"),
    line("quality", "dt", "pct_flagged", "Share of receipts with a data-quality flag, per day (kept, not deleted)", 0, 13, 3, 6,
         fmt=X2, y_title="% flagged", x_title="Business day"),
    bar("pairs_summary", "employee_tier", "median_share", "No sign of employee–manager collusion", 3, 13, 3, 6,
        desc="Median share of an employee's approvals that come from their most frequent manager. Same for flagged and normal staff.",
        horizontal=False, fmt=PCT1, cat_title="Employee tier", val_title="Top manager's share", sort=None, agg="avg"),
]

p6 = [
    text(["# Which three restaurants would you review on Monday?",
          "Both strategies use the preceding 28 days. Above median ranks void dollars above the typical restaurant’s void rate, adjusted for sales. The baseline ranks total void dollars."], 0, 0, 6, 2),
    filt("filter-single-select", "review_date", "Review Monday", ["monday_picks", "monday_coverage"],
         0, 2, 3, 2, default=["2026-06-01"]),
    table("monday_picks", [("review_date", "Monday", "string", None), ("strategy", "Strategy", "string", None),
          ("position", "Rank", "int", "0"), ("store_name", "Restaurant", "string", None)],
          "Three reviews per strategy", 0, 4, 3, 6),
    bar("monday_coverage", "strategy", "coverage", "Following week: share of chain excess covered", 3, 4, 3, 6,
        fmt=PCT1, agg="avg", cat_title="Strategy", val_title="Coverage",
        desc="Excess uses the median frozen on Sunday. Clearing the filter shows mean weekly coverage."),
    bar("monday_history", "strategy", "coverage", "All evaluable weeks: average coverage", 0, 10, 6, 5,
        fmt=PCT1, agg="avg", cat_title="Strategy", val_title="Mean weekly coverage",
        desc="Each week carries equal weight. Weeks with zero chain excess have undefined coverage and are excluded."),
]

def taller_header(widgets):
    for w in widgets:
        if w["position"]["y"] > 0:
            w["position"]["y"] += 1
        elif "multilineTextboxSpec" in w["widget"]:
            w["position"]["height"] += 1
    return widgets


for _p in (p1, p2, p3, p4, p5, p6):
    taller_header(_p)

PAGES = [("overview", "1 · Overview", p1), ("restaurants", "2 · Restaurants", p2), ("cases", "3 · Review cases", p3),
         ("deep_dive", "4 · Deep dive", p4), ("trust", "5 · Can we trust it?", p5), ("monday_review", "6 · Monday Review", p6)]

dashboard = {
    "datasets": [{"name": k, "displayName": v[0], "queryLines": [l + "\n" for l in v[1].strip().splitlines()]} for k, v in DATASETS.items()],
    "pages": [{"name": n, "displayName": d, "layout": w, "pageType": "PAGE_TYPE_CANVAS"} for n, d, w in PAGES],
    "uiSettings": {"theme": {"widgetHeaderAlignment": "ALIGNMENT_UNSPECIFIED"}},
}

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "register_risk.lvdash.json")
with open(out, "w") as f:
    json.dump(dashboard, f, indent=2)
used = {q["query"]["datasetName"] for _, _, ws in PAGES for w in ws for q in w["widget"].get("queries", [])}
print(f"wrote {out}: {len(DATASETS)} datasets ({len(set(DATASETS) - used)} unused: {sorted(set(DATASETS) - used)}), "
      f"{sum(len(w) for _, _, w in PAGES)} widgets on {len(PAGES)} pages")
