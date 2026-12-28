from __future__ import annotations
import ast, copy, gzip, json, math, re, shutil, subprocess, sys
from collections import defaultdict
from pathlib import Path
import altair as alt
import numpy as np
import polars as pl
import vl_convert as vl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CSV = ROOT / "CSV" / "Social_media_impact_on_life_clean.csv"
SCHEMA = "https://vega.github.io/schema/vega-lite/v6.4.1.json"
CHART_WIDTH, BAR_HEIGHT, FACET_ROW_HEIGHT, OUTCOME_FACET_ROW_HEIGHT, COUNT_PANEL_HEIGHT, HEATMAP_SIZE, PAD, SMALL_N = 800, 250, 75, 150, 100, 500, 8, 30
IMPACT_ORDER = ["Beneficial", "Neutral", "Negative"]
IMPACT_RANGE = ["#2171b5", "#969696", "#cb181d"]
USAGE_ORDER = ["<3 hours", "3-<5 hours", "5-<7 hours", "7-<10 hours", "10+ hours"]
LATE_NIGHT_ORDER = ["No", "Yes"]
COMPARISON_ORDER = ["Never", "Rarely", "Sometimes", "Frequently", "Always"]
ACADEMIC_ORDER = ["High School", "Undergraduate", "Postgraduate"]
GENDER_ORDER = ["Female", "Male", "Non-Binary", "Prefer not to say"]
DEVICE_ORDER = ["Smartphone", "Tablet", "Laptop/PC"]
OUTCOME_ORDER = [("Sleep_Duration_Hours", "Sleep Duration (hours)"), ("Mental_Health_Index", "Mental Health Index"), ("Perceived_Stress_Score", "Perceived Stress Score"), ("Academic_Performance_GPA", "Academic Performance (GPA)")]
PILOTS = ["late_night_impact", "late_night_numeric_outcomes"]
CHARTS = ["usage_hist", "daily_usage_gpa_relation", "daily_usage_sleep_duration_relation", "daily_usage_mental_health_relation", "impact_by_usage", "outcome_distributions_by_usage", "late_night_impact", "late_night_numeric_outcomes", "platform_impact", "academic_and_platform_comp", "stress_by_comparison", "daily_usage_sleep_quality_relation", "weekend_hist", "daily_usage_to_gender_and_device", "corr_chart"]
CONDITIONS = ["full", "tiktok_age_18_20"]

def chart_title(text, subtitle=None):
    return alt.TitleParams(text=text, subtitle=subtitle, anchor="middle")

def valid_n(df, col):
    return int(df.select(pl.col(col).drop_nulls().drop_nans().len()).item())

def n_subtitle(df, valid_columns=None, caveat=None):
    lines = [caveat] if caveat else []
    if valid_columns:
        lines.append(f"Valid n (of {df.height:,}): " + "; ".join(f"{label.split(' (')[0]} {valid_n(df, col):,}" for col, label in valid_columns))
    else:
        lines.append(f"n = {df.height:,}")
    return lines

def small_n_flag(n):
    return "; SMALL n" if n < SMALL_N else ""

def group_label(name, n):
    return f"{name} (n = {n:,})" + small_n_flag(n)

def ns_base():
    return {"alt": alt, "pl": pl, "CHART_WIDTH": CHART_WIDTH, "SCATTER_HEIGHT": 200, "BAR_HEIGHT": BAR_HEIGHT, "FACET_ROW_HEIGHT": FACET_ROW_HEIGHT, "OUTCOME_FACET_ROW_HEIGHT": OUTCOME_FACET_ROW_HEIGHT, "COUNT_PANEL_HEIGHT": COUNT_PANEL_HEIGHT, "HEATMAP_SIZE": HEATMAP_SIZE, "PAD": PAD, "SMALL_N": SMALL_N, "IMPACT_ORDER": IMPACT_ORDER, "IMPACT_RANGE": IMPACT_RANGE, "USAGE_ORDER": USAGE_ORDER, "LATE_NIGHT_ORDER": LATE_NIGHT_ORDER, "COMPARISON_ORDER": COMPARISON_ORDER, "ACADEMIC_ORDER": ACADEMIC_ORDER, "GENDER_ORDER": GENDER_ORDER, "DEVICE_ORDER": DEVICE_ORDER, "OUTCOME_ORDER": OUTCOME_ORDER, "chart_title": chart_title, "valid_n": valid_n, "n_subtitle": n_subtitle, "small_n_flag": small_n_flag, "group_label": group_label}

def load_builders():
    source = (ROOT / "PY" / "Social_media_impact_on_life.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    wanted = set(CHARTS) | {"build_" + x for x in CHARTS} | {"export_" + x + "_spec" for x in CHARTS} | {"summarize_gender_device", "summarize_corr"}
    ns = ns_base()
    for outer in tree.body:
        if not isinstance(outer, ast.FunctionDef) or outer.name != "_":
            continue
        nested = [node for node in outer.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
        if nested:
            module = ast.Module(body=copy.deepcopy(nested), type_ignores=[])
            ast.fix_missing_locations(module)
            exec(compile(module, "notebook_builder_cell", "exec"), ns)
    missing = [name for name in wanted if name not in ns]
    if missing:
        raise RuntimeError("Builder tidak ditemukan: " + ", ".join(sorted(missing)))
    return ns

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")

def box_stats(values):
    vals = [float(v) for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if not vals:
        return {"n": 0, "median": None, "q1": None, "q3": None, "whisker": {"low": None, "high": None}, "outlier_count": 0}
    a = np.asarray(vals, dtype=float)
    q1, med, q3 = [float(np.quantile(a, q, method="linear")) for q in (0.25, 0.5, 0.75)]
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    inside = a[(a >= low) & (a <= high)]
    return {"n": int(a.size), "median": med, "q1": q1, "q3": q3, "whisker": {"low": float(inside.min()), "high": float(inside.max())}, "outlier_count": int(((a < low) | (a > high)).sum())}

def columns_for(name):
    return {
        "usage_hist": ["Daily_Usage_Hours"],
        "daily_usage_gpa_relation": ["Academic_Performance_GPA", "Daily_Usage_Hours", "Age", "Primary_Platform"],
        "daily_usage_sleep_duration_relation": ["Sleep_Duration_Hours", "Daily_Usage_Hours", "Age"],
        "daily_usage_mental_health_relation": ["Mental_Health_Index", "Daily_Usage_Hours", "Age"],
        "impact_by_usage": ["Daily_Usage_Category", "Overall_Impact"],
        "outcome_distributions_by_usage": ["Daily_Usage_Category", "Sleep_Duration_Hours", "Mental_Health_Index", "Perceived_Stress_Score", "Academic_Performance_GPA"],
        "platform_impact": ["Primary_Platform", "Overall_Impact"],
        "academic_and_platform_comp": ["Primary_Platform", "Academic_Level"],
        "stress_by_comparison": ["Social_Comparison_Frequency", "Perceived_Stress_Score"],
        "daily_usage_sleep_quality_relation": ["Sleep_Quality_Score", "Daily_Usage_Hours", "Sleep_Quality_Category"],
        "weekend_hist": ["Weekend_Extra_Hours"],
        "late_night_impact": ["Late_Night_Usage", "Overall_Impact"],
        "late_night_numeric_outcomes": ["Late_Night_Usage", "Sleep_Duration_Hours", "Mental_Health_Index", "Perceived_Stress_Score", "Academic_Performance_GPA"],
        "daily_usage_to_gender_and_device": ["Gender", "Device_Type", "Mean_Daily_Usage_Hours", "CI_Lower", "CI_Upper", "Group_N", "Small_Flag"],
        "corr_chart": ["row", "column", "r", "pairwise_n", "label"],
    }[name]

def group_counts_late(df):
    rows=[]
    for order,label in enumerate(LATE_NIGHT_ORDER):
        group=df.filter(pl.col("Late_Night_Usage") == (label == "Yes"))
        for col,outcome in OUTCOME_ORDER:
            n=valid_n(group,col); rows.append({"Lookup_Key": f"{outcome}|{label}", "Group_Label": group_label(label,n), "Group_Order": order})
    return rows

def group_counts_stress(df):
    rows=[]
    for order,label in enumerate(COMPARISON_ORDER):
        group=df.filter(pl.col("Social_Comparison_Frequency") == label); n=valid_n(group,"Perceived_Stress_Score")
        rows.append({"Social_Comparison_Frequency": label, "Comparison_Order": order, "Comparison_Label": group_label(label,n), "Valid_N": n})
    return rows

def impact_rows(df, category_col):
    if category_col == "Daily_Usage_Category":
        categories = USAGE_ORDER
    else:
        categories = df.group_by(category_col).agg(pl.len().alias("Total")).sort("Total", descending=True)[category_col].to_list()
    rows=[]
    for category in categories:
        group=df.filter(pl.col(category_col)==category); total=group.height
        for impact in IMPACT_ORDER:
            count=group.filter(pl.col("Overall_Impact")==impact).height
            rows.append({"category": category, "impact": impact, "count": int(count), "total": int(total), "share": float(count/total) if total else None})
    return rows

def academic_cells(df):
    platforms=df.group_by("Primary_Platform").agg(pl.len().alias("Total")).sort("Total", descending=True)["Primary_Platform"].to_list()
    rows=[]
    for platform in platforms:
        for academic in ACADEMIC_ORDER:
            count=df.filter((pl.col("Primary_Platform")==platform)&(pl.col("Academic_Level")==academic)).height
            if count:
                rows.append({"platform": platform, "academic_level": academic, "count": int(count), "small_n": count < SMALL_N, "small_flag": "SMALL n (<30)" if count < SMALL_N else ""})
    return rows

def half_hour_bins(df):
    counts=defaultdict(int)
    for value in df["Weekend_Extra_Hours"].drop_nulls().to_list():
        start=round(math.floor(float(value)/0.5)*0.5,10); counts[start]+=1
    return [{"bin_start": float(start), "bin_end": float(round(start+0.5,10)), "count": int(counts[start])} for start in sorted(counts)]

def maxbins_fixture(df, ns):
    rows=df.select(["Daily_Usage_Hours"]).to_dicts()
    spec=ns["export_usage_hist_spec"](df)
    runtime=copy.deepcopy(spec); runtime["data"]={"values": rows}
    scene=vl.vegalite_to_scenegraph(runtime, vl_version="6.4")
    descriptions=[]
    def walk(v):
        if isinstance(v,dict):
            d=v.get("description")
            if isinstance(d,str) and "Count of Records:" in d: descriptions.append(d)
            for child in v.values(): walk(child)
        elif isinstance(v,list):
            for child in v: walk(child)
    walk(scene)
    pattern=re.compile(r"Daily Usage \(hours\):\s*(.*?)\s*;\s*Count of Records:\s*([\d,]+)")
    bins=[]
    for d in descriptions:
        m=pattern.search(d)
        if m: bins.append({"bin_label":m.group(1),"count":int(m.group(2).replace(",",""))})
    if not bins: raise RuntimeError("Tidak bisa membaca bin usage_hist dari scenegraph")
    return bins

def pairwise_corr(df, x, y):
    values=df.select([x,y]).drop_nulls()
    if values.height < 2: return None
    a=np.asarray(values[x].to_list(),dtype=float); b=np.asarray(values[y].to_list(),dtype=float)
    mask=np.isfinite(a)&np.isfinite(b); a=a[mask];b=b[mask]
    if len(a)<2 or np.std(a)==0 or np.std(b)==0:return None
    return float(np.corrcoef(a,b)[0,1])

def scatter_fixture(name, df):
    if name=="daily_usage_gpa_relation": x,y,group="Academic_Performance_GPA","Daily_Usage_Hours","Primary_Platform"
    elif name=="daily_usage_sleep_duration_relation": x,y,group="Sleep_Duration_Hours","Daily_Usage_Hours","Age"
    elif name=="daily_usage_mental_health_relation": x,y,group="Mental_Health_Index","Daily_Usage_Hours","Age"
    else: x,y,group="Sleep_Quality_Score","Daily_Usage_Hours","Sleep_Quality_Category"
    points=df.filter(pl.col(x).is_not_null()&pl.col(y).is_not_null()).height
    panel=df.group_by(group).agg(pl.len().alias("count")).sort(group).to_dicts()
    result={"chart":name,"n_total":df.height,"n_valid":int(points),"pairwise_pearson":pairwise_corr(df,x,y),"panel_group":group,"panel_counts":panel}
    if name=="daily_usage_sleep_quality_relation":
        result["category_counts"]=[{"category":category,"count":int(df.filter(pl.col("Sleep_Quality_Category")==category).height)} for category in ["Very Poor","Poor","Neutral","Good","Excellent"]]
    return result

def meta_for(name, df, condition):
    base={"chart":name,"condition":condition,"n_total":df.height,"columns":columns_for(name)}
    if name=="usage_hist": base.update(title="Daily Usage Hours Distribution",subtitle=n_subtitle(df),n_valid=valid_n(df,"Daily_Usage_Hours"),bin={"method":"maxbins","maxbins":20})
    elif name=="impact_by_usage": base.update(title="Overall Impact by Daily Usage Category",subtitle=n_subtitle(df,caveat="Compared by daily usage category; observational data, not causal evidence."),n_valid=df.height)
    elif name=="platform_impact": base.update(title="Overall Impact by Primary Platform",subtitle=n_subtitle(df,caveat="Compared by primary platform; observational data, not causal evidence."),n_valid=df.height)
    elif name=="academic_and_platform_comp": base.update(title="Academic Level by Primary Platform",subtitle=n_subtitle(df)+["Cells with n < 30 are marked SMALL n (<30)."],n_valid=df.height,small_n_threshold=SMALL_N)
    elif name=="stress_by_comparison":
        groups=group_counts_stress(df); base.update(title="Perceived Stress by Social Comparison Frequency",subtitle=n_subtitle(df,valid_columns=[("Perceived_Stress_Score","Perceived Stress Score")],caveat="Compared by social comparison frequency; observational data, not causal evidence."),valid_n=valid_n(df,"Perceived_Stress_Score"),groups=groups,datasets={"group_counts":groups})
    elif name=="weekend_hist": base.update(title="Weekend Extra Hours Distribution",subtitle=n_subtitle(df,caveat="Histogram with 0.5-hour bin width."),n_valid=valid_n(df,"Weekend_Extra_Hours"),bin={"method":"fixed","width_hours":0.5})
    elif name in ("daily_usage_gpa_relation","daily_usage_sleep_duration_relation","daily_usage_mental_health_relation","daily_usage_sleep_quality_relation"):
        info={
            "daily_usage_gpa_relation": ("Daily Usage and Academic Performance", "Academic_Performance_GPA", "Daily_Usage_Hours", "n = {valid:,} of {total:,} (records without GPA excluded). LOESS trend line.", "Observational association; not evidence of causality.", ["brush"]),
            "daily_usage_sleep_duration_relation": ("Daily Usage and Sleep Duration", "Sleep_Duration_Hours", "Daily_Usage_Hours", "n = {total:,}. LOESS trend line for all records.", "Observational association; not evidence of causality.", ["brush"]),
            "daily_usage_mental_health_relation": ("Daily Usage and Mental Health Index", "Mental_Health_Index", "Daily_Usage_Hours", "n = {total:,}. LOESS trend line for all records.", "Observational association; not evidence of causality.", ["brush"]),
            "daily_usage_sleep_quality_relation": ("Daily Usage and Sleep Quality", "Sleep_Quality_Score", "Daily_Usage_Hours", "n = {total:,}", "Observational association; not evidence of causality.", ["nearest"]),
        }[name]
        valid=valid_n(df,info[1]); subtitle=info[3].format(valid=valid,total=df.height)
        base.update(title=info[0],subtitle=[info[4],subtitle],n_total=df.height,n_valid=valid,pairwise_pearson=pairwise_corr(df,info[1],info[2]),shared_parameters=info[5])
        if name=="daily_usage_sleep_quality_relation": base["category_counts"]=[{"category":x,"count":int(df.filter(pl.col("Sleep_Quality_Category")==x).height)} for x in ["Very Poor","Poor","Neutral","Good","Excellent"]]
        else: base["panel_group"]={"daily_usage_gpa_relation":"Primary_Platform","daily_usage_sleep_duration_relation":"Age","daily_usage_mental_health_relation":"Age"}[name]
    elif name=="outcome_distributions_by_usage":
        groups=[]
        for order,label in enumerate(USAGE_ORDER):
            group=df.filter(pl.col("Daily_Usage_Category")==label)
            for col,outcome in OUTCOME_ORDER:
                n=valid_n(group,col);groups.append({"Lookup_Key":f"{outcome}|{label}","Group_Label":group_label(label,n),"Group_Order":order})
        base.update(title="Outcome Distributions by Daily Usage Category",subtitle=n_subtitle(df,valid_columns=OUTCOME_ORDER,caveat="Compared by daily usage category; observational data, not causal evidence."),valid_n={label:valid_n(df,col) for col,label in OUTCOME_ORDER},groups=groups,datasets={"group_counts":groups},data_format="wide")
    elif name=="late_night_impact": base.update(title="Overall Impact Compared by Late-Night Usage",subtitle=n_subtitle(df,caveat="Compared by late-night usage; observational data, not causal evidence."),valid_n={"Late Night Usage":valid_n(df,"Late_Night_Usage"),"Overall Impact":valid_n(df,"Overall_Impact")})
    elif name=="late_night_numeric_outcomes":
        groups=group_counts_late(df); base.update(data_format="wide",title="Outcomes Compared by Late-Night Usage",subtitle=n_subtitle(df,valid_columns=OUTCOME_ORDER,caveat="Compared by late-night usage; observational data, not causal evidence."),valid_n={label:valid_n(df,col) for col,label in OUTCOME_ORDER},groups=groups,datasets={"group_counts":groups})
    elif name=="daily_usage_to_gender_and_device":
        base.update(title="Mean Daily Usage by Gender and Device",subtitle=n_subtitle(df,caveat="Mean with 95% CI; observational data, not causal evidence; groups with n < 30 are marked and CI hidden."),n_valid=valid_n(df,"Daily_Usage_Hours"),small_n_threshold=SMALL_N,confidence_level=0.95)
    elif name=="corr_chart":
        caveat="Pearson correlation; pairwise valid n is shown in each tooltip; observational data, not causal evidence."
        if df.height<SMALL_N: caveat += " Correlation may be unstable when n < 30."
        base.update(title="Correlation Matrix",subtitle=n_subtitle(df,caveat=caveat),n_total=df.height,pairwise_n_rule="Pairwise complete observations per row/column pair.")
    return base

def fixture_for(name, df, condition, ns):
    out={"chart":name,"condition":condition,"n_total":df.height}
    if name=="usage_hist": out.update(n_valid=valid_n(df,"Daily_Usage_Hours"),bin_spec={"maxbins":20},bins=maxbins_fixture(df,ns))
    elif name=="impact_by_usage": out.update(n_valid=df.height,share_by_category=impact_rows(df,"Daily_Usage_Category"))
    elif name=="platform_impact": out.update(n_valid=df.height,share_by_category=impact_rows(df,"Primary_Platform"))
    elif name=="academic_and_platform_comp": out.update(n_valid=df.height,cells=academic_cells(df),small_n_threshold=SMALL_N)
    elif name=="stress_by_comparison":
        boxes=[]
        for category in COMPARISON_ORDER:
            group=df.filter(pl.col("Social_Comparison_Frequency")==category); stats=box_stats(group["Perceived_Stress_Score"].to_list()); stats.update(category=category,valid_n=valid_n(group,"Perceived_Stress_Score")); boxes.append(stats)
        out.update(quartile_method="linear",whisker_rule="Tukey 1.5 IQR",outliers_included=True,boxplots=boxes)
    elif name in ("daily_usage_gpa_relation","daily_usage_sleep_duration_relation","daily_usage_mental_health_relation","daily_usage_sleep_quality_relation"): out.update(scatter_fixture(name,df))
    elif name=="outcome_distributions_by_usage":
        boxes=[]
        for col,label in OUTCOME_ORDER:
            groups=[]
            for usage in USAGE_ORDER:
                group=df.filter(pl.col("Daily_Usage_Category")==usage);stats=box_stats(group[col].to_list());stats.update(category=usage,outcome=col,outcome_label=label);groups.append(stats)
            boxes.append({"outcome":col,"outcome_label":label,"groups":groups})
        out.update(data_format="wide",quartile_method="linear",whisker_rule="Tukey 1.5 IQR",outliers_included=True,valid_n={label:valid_n(df,col) for col,label in OUTCOME_ORDER},boxplots=boxes)
    elif name=="weekend_hist": out.update(n_valid=valid_n(df,"Weekend_Extra_Hours"),bin_spec={"width_hours":0.5},bins=half_hour_bins(df))
    elif name=="late_night_impact":
        rows=[]
        for label in LATE_NIGHT_ORDER:
            group=df.filter(pl.col("Late_Night_Usage")== (label=="Yes")); total=group.height
            for impact in IMPACT_ORDER:
                count=group.filter(pl.col("Overall_Impact")==impact).height; rows.append({"category":label,"impact":impact,"count":int(count),"total":int(total),"share":float(count/total) if total else None})
        out.update(valid_n={"Late Night Usage":valid_n(df,"Late_Night_Usage"),"Overall Impact":valid_n(df,"Overall_Impact")},share_by_category=rows)
    elif name=="late_night_numeric_outcomes":
        boxes=[]
        for column,label in OUTCOME_ORDER:
            groups=[]
            for late_label in LATE_NIGHT_ORDER:
                group=df.filter(pl.col("Late_Night_Usage")== (late_label=="Yes")); stats=box_stats(group[column].to_list()); stats.update(category=late_label,outcome=column,outcome_label=label); groups.append(stats)
            boxes.append({"outcome":column,"outcome_label":label,"groups":groups})
        out.update(data_format="wide",quartile_method="linear",whisker_rule="Tukey 1.5 IQR",outliers_included=True,valid_n={label:valid_n(df,col) for col,label in OUTCOME_ORDER},boxplots=boxes)
    elif name=="daily_usage_to_gender_and_device":
        out.update(summary_rows=ns["summarize_gender_device"](df).to_dicts(),small_n_threshold=SMALL_N,ci_method="normal 95%")
    elif name=="corr_chart":
        out.update(summary_rows=ns["summarize_corr"](df).to_dicts(),numeric_fields=["Age", "Daily Usage (hours)", "Weekend Extra Hours", "Sleep Duration (hours)", "Sleep Quality Score", "Perceived Stress Score", "Mental Health Index", "Academic Performance (GPA)"])
    return out

def kpi_summary(df, total_records):
    n = int(df.height)
    daily = df["Daily_Usage_Hours"].drop_nulls().drop_nans()
    stress = df["Perceived_Stress_Score"].drop_nulls().drop_nans()
    gpa = df["Academic_Performance_GPA"].drop_nulls().drop_nans()

    def clean_number(value):
        if value is None:
            return None
        value = float(value)
        return value if math.isfinite(value) else None

    def measure(series):
        valid = int(len(series))
        return {
            "mean": clean_number(series.mean()),
            "n_valid": valid,
            "n_total": n,
            "n_missing": n - valid,
        }

    daily_measure = measure(daily)
    daily_measure["median"] = clean_number(daily.median())
    impact_counts = {
        label: int(df.filter(pl.col("Overall_Impact") == label).height)
        for label in IMPACT_ORDER
    }
    impact_pcts = {
        label: (count * 100.0 / n if n else None)
        for label, count in impact_counts.items()
    }
    return {
        "records": n,
        "total_records": int(total_records),
        "daily_usage": daily_measure,
        "stress": measure(stress),
        "gpa": measure(gpa),
        "impact_counts": impact_counts,
        "beneficial_pct": impact_pcts["Beneficial"],
        "neutral_pct": impact_pcts["Neutral"],
        "negative_pct": impact_pcts["Negative"],
    }

def kpi_meta_for(summary, condition):
    fmt = lambda value, nd=2, unit="": "-" if value is None else f"{value:,.{nd}f}{unit}"
    return {
        "component": "kpi",
        "condition": condition,
        "title": "Key Indicators",
        "subtitle": [f"{summary['records']:,} filtered records from {summary['total_records']:,} clean records."],
        "caveat": "Impact shares use the filtered record count; missing stress and GPA values are excluded from their means.",
        "cards": [
            {"label": "Records", "value_path": "records", "format": "integer", "caption": f"of {summary['total_records']:,}"},
            {"label": "Average Daily Usage", "value_path": "daily_usage.mean", "format": "decimal2", "suffix": " hours", "caption": f"median {fmt(summary['daily_usage']['median'])} hours"},
            {"label": "Average of Perceived Stress Score", "value_path": "stress.mean", "format": "decimal2", "caption": f"n = {summary['stress']['n_valid']:,} of {summary['records']:,}"},
            {"label": "Average GPA", "value_path": "gpa.mean", "format": "decimal2", "caption": f"n = {summary['gpa']['n_valid']:,} of {summary['records']:,}"},
            {"label": "Beneficial Share", "value_path": "beneficial_pct", "format": "decimal1", "suffix": "%"},
        ],
    }

def preview_html(manifest):
    chart_sections=[]
    for chart in manifest["charts"]:
        chart_sections.append(
            f'<section class="chart"><h2 id="title-{chart["name"]}">{chart["name"]}</h2>'
            f'<div class="subtitle" id="subtitle-{chart["name"]}"></div>'
            f'<div class="error" id="error-{chart["name"]}" hidden></div>'
            f'<div id="view-{chart["name"]}"></div></section>'
        )
    vega=vl.get_vega_version(); embed=vl.get_vega_embed_version()
    template=r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,"><title>Social Media Impact - 8C-3 Export Preview</title>
<script src="https://cdn.jsdelivr.net/npm/vega@__VEGA__/build/vega.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-lite@6.4.1/build/vega-lite.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-embed@__EMBED__/build/vega-embed.min.js"></script>
<style>
body{font-family:system-ui,sans-serif;margin:2rem;color:#222}.runtime{background:#f4f4f4;padding:.75rem;border-radius:.4rem}.chart,.kpi{margin:2rem 0 3rem}.subtitle,.caveat{white-space:pre-line;color:#555}.error{color:#9b1c1c;background:#fff0f0;border:1px solid #e0a0a0;padding:.75rem;white-space:pre-wrap}.kpi-cards{display:flex;flex-wrap:wrap;gap:1rem}.kpi-card{border:1px solid #ddd;border-radius:.5rem;padding:1rem;min-width:12rem}.kpi-value{font-size:1.6rem;font-weight:650;margin:.25rem 0}.kpi-caption{color:#666;font-size:.9rem}
</style>
</head><body>
<h1>Social Media Impact - 8C-3 Export Preview</h1>
<p class="runtime">Pinned runtime: Vega __VEGA__, Vega-Lite 6.4.1, vega-embed __EMBED__.</p>
<label for="condition">Condition: </label><select id="condition"><option value="full">Full</option><option value="tiktok_age_18_20">TikTok + Age 18-20</option></select>
@@CHART_SECTIONS@@
<section class="kpi"><h2 id="title-kpi">kpi</h2><div class="subtitle" id="subtitle-kpi"></div><div class="caveat" id="caveat-kpi"></div><div class="error" id="error-kpi" hidden></div><div class="kpi-cards" id="view-kpi"></div></section>
<div class="error" id="error-preview" hidden></div>
<script>
const exportRoot=new URL('../',document.baseURI);
async function fetchJson(url,label){
 let response;
 try{response=await fetch(url,{cache:'no-store'});}catch(e){throw new Error(`${label} URL="${url}" network error: ${e.message||e}`);}
 if(!response.ok)throw new Error(`${label} URL="${url}" HTTP ${response.status}`);
 return response.json();
}
function filePath(item,field,condition){
 if(!Object.prototype.hasOwnProperty.call(item,field))throw new Error(`Missing manifest field "${field}" for "${item.name||item.component}"`);
 const mapping=item[field];
 if(!mapping||typeof mapping!=='object'||!mapping[condition])throw new Error(`Missing manifest field "${field}.${condition}" for "${item.name||item.component}"`);
 return new URL(mapping[condition],exportRoot).href;
}
async function readManifest(){return fetchJson(new URL('manifest.json',exportRoot).href,'manifest');}
async function getJson(item,field,condition){return fetchJson(filePath(item,field,condition),`${item.name||item.component} ${field} condition="${condition}"`);}
function fail(id,label,error){const element=document.getElementById(id);element.hidden=false;element.textContent=`Export preview error for ${label}: ${error.message||error}`;}
async function renderChart(chart,condition){
 const spec=await getJson(chart,'spec_files',condition),data=await getJson(chart,'data_files',condition),meta=await getJson(chart,'meta_files',condition);
 document.getElementById('title-'+chart.name).textContent=meta.title||chart.name;
 document.getElementById('subtitle-'+chart.name).textContent=(meta.subtitle||[]).join('\n');
 const runtime=structuredClone(spec);runtime.data={values:data.rows};runtime.datasets=runtime.datasets||{};
 for(const dataset of chart.required_datasets||[]){const rows=meta.datasets&&meta.datasets[dataset];if(!rows)throw new Error(`chart="${chart.name}" condition="${condition}" missing dataset "${dataset}" in meta.datasets`);runtime.datasets[dataset]=rows;}
 const view=document.getElementById('view-'+chart.name);view.replaceChildren();await vegaEmbed(view,runtime,{actions:false});
}
function valueAtPath(object,path){return path.split('.').reduce((value,key)=>value==null?null:value[key],object);}
function formatKpi(value,format){
 if(value==null||!Number.isFinite(Number(value)))return '-';
 if(format==='integer')return new Intl.NumberFormat('en-US',{maximumFractionDigits:0}).format(value);
 if(format==='decimal1')return Number(value).toFixed(1);
 return Number(value).toFixed(2);
}
async function renderKpi(component,condition){
 const data=await getJson(component,'data_files',condition),meta=await getJson(component,'meta_files',condition),summary=data.kpi;
 document.getElementById('title-kpi').textContent=meta.title||'Key Indicators';
 document.getElementById('subtitle-kpi').textContent=(meta.subtitle||[]).join('\n');
 document.getElementById('caveat-kpi').textContent=meta.caveat||'';
 const host=document.getElementById('view-kpi');host.replaceChildren();
 for(const definition of meta.cards||[]){
  const card=document.createElement('article');card.className='kpi-card';
  const label=document.createElement('div');label.textContent=definition.label;
  const value=document.createElement('div');value.className='kpi-value';value.textContent=formatKpi(valueAtPath(summary,definition.value_path),definition.format)+(definition.suffix||'');
  card.append(label,value);
  if(definition.caption){const caption=document.createElement('div');caption.className='kpi-caption';caption.textContent=definition.caption;card.append(caption);}
  host.append(card);
 }
}
async function renderAll(){
 const condition=document.getElementById('condition').value;
 document.getElementById('error-preview').hidden=true;
 try{
  const manifest=await readManifest();
  for(const chart of manifest.charts||[]){
   document.getElementById('error-'+chart.name).hidden=true;
   try{await renderChart(chart,condition);}catch(error){fail('error-'+chart.name,chart.name,error);}
  }
  for(const component of manifest.non_chart_components||[]){
   document.getElementById('error-'+component.name).hidden=true;
   try{await renderKpi(component,condition);}catch(error){fail('error-'+component.name,component.name,error);}
  }
 }catch(error){fail('error-preview','manifest',error);}
}
document.getElementById('condition').addEventListener('change',renderAll);renderAll();
</script></body></html>
'''
    return (template
            .replace('__VEGA__',vega)
            .replace('__EMBED__',embed)
            .replace('@@CHART_SECTIONS@@','\n'.join(chart_sections)))

def manifest_for(records, kpi_record):
    sections={"usage_hist":"Overview","daily_usage_gpa_relation":"Usage and Outcomes","daily_usage_sleep_duration_relation":"Usage and Outcomes","daily_usage_mental_health_relation":"Usage and Outcomes","impact_by_usage":"Usage and Outcomes","outcome_distributions_by_usage":"Usage and Outcomes","late_night_impact":"Late-Night Usage","late_night_numeric_outcomes":"Late-Night Usage","platform_impact":"Segments","academic_and_platform_comp":"Segments","stress_by_comparison":"Segments","daily_usage_sleep_quality_relation":"Segments","weekend_hist":"Drill-Down","daily_usage_to_gender_and_device":"Segments","corr_chart":"Relationships"}
    by={record["name"]:record for record in records}
    charts=[]
    for name in CHARTS:
        record=by[name]
        extra=record["required_datasets"]
        shared={"daily_usage_gpa_relation":["brush"],"daily_usage_sleep_duration_relation":["brush"],"daily_usage_mental_health_relation":["brush"],"daily_usage_sleep_quality_relation":["nearest"],"corr_chart":["hover"]}.get(name,[])
        if name=="daily_usage_to_gender_and_device":
            shared={"name":"Device_Type","type":"point","fields":["Device_Type"],"defined_in":"count_chart","used_by":["count_chart","mean_chart"],"count_chart_legend":"hidden"}
        charts.append({"name":name,"section":sections[name],"spec_files":record["spec_files"],"data_columns":columns_for(name),"primary_dataset":"chart_rows","required_datasets":extra,"dataset_sources":{"chart_rows":"data.rows",**{dataset:f"meta.datasets.{dataset}" for dataset in extra}},"shared_parameters":shared,"meta_fields":record["meta_fields"],"conditions":CONDITIONS,"data_files":record["data_files"],"meta_files":record["meta_files"],"fixture_files":record["fixture_files"]})
    sql_contract={
        "filter_scope":"Apply the same validated global filters before each aggregation.",
        "gender_and_device":{
            "group_by":["Gender","Device_Type"],
            "Group_N":"count(Daily_Usage_Hours)",
            "mean":"avg(Daily_Usage_Hours)",
            "sample_standard_deviation":"stddev_samp(Daily_Usage_Hours)",
            "ci_lower":"avg(Daily_Usage_Hours) - 1.96 * stddev_samp(Daily_Usage_Hours) / sqrt(count(Daily_Usage_Hours)); NULL when count < 30",
            "ci_upper":"avg(Daily_Usage_Hours) + 1.96 * stddev_samp(Daily_Usage_Hours) / sqrt(count(Daily_Usage_Hours)); NULL when count < 30",
            "small_flag":"SMALL n (<30) when Group_N < 30; otherwise empty string",
            "count_panel":"sum(Group_N) grouped by Device_Type from the same 12-row summary"
        },
        "corr_chart":{
            "r":"corr(x, y), which uses pairwise complete non-NULL observations",
            "pairwise_n":"count(*) FILTER (WHERE x IS NOT NULL AND y IS NOT NULL)"
        },
        "kpi":{
            "records":"count(*) after all selected filters",
            "total_records":"count(*) from the clean source without filters",
            "daily_usage_mean":"avg(Daily_Usage_Hours)",
            "daily_usage_median":"percentile_cont(0.5) WITHIN GROUP (ORDER BY Daily_Usage_Hours)",
            "stress_mean":"avg(Perceived_Stress_Score); valid n = count(Perceived_Stress_Score); missing = records - valid n",
            "gpa_mean":"avg(Academic_Performance_GPA); valid n = count(Academic_Performance_GPA); missing = records - valid n",
            "impact_share":"100.0 * count(*) FILTER (WHERE Overall_Impact = category) / NULLIF(records, 0)"
        }
    }
    return {"schema_version":"8C-3","library_versions":{"vega":vl.get_vega_version(),"vega_lite":"6.4.1","vega_embed":vl.get_vega_embed_version(),"vl_convert":vl.__version__},"conditions":r_conditions,"backend_sql_contract":sql_contract,"charts":charts,"non_chart_components":[{"name":"kpi","type":"html_summary","conditions":CONDITIONS,"data_key":"kpi","data_files":kpi_record["data_files"],"meta_files":kpi_record["meta_files"],"fixture_files":kpi_record["fixture_files"],"meta_fields":kpi_record["meta_fields"]}]}

def clear_export():
    for child in HERE.iterdir():
        if child.name in {Path(__file__).name, "check_preview.py", "check_spec_fields.py"}: continue
        if child.is_dir(): shutil.rmtree(child)
        else: child.unlink()
    for folder in ("specs","data","meta","fixtures","preview"): (HERE/folder).mkdir(parents=True,exist_ok=True)

def main():
    global r_conditions
    if not CSV.is_file():
        raise FileNotFoundError(f"Dataset bersih tidak ditemukan: {CSV}")
    clear_export(); df=pl.read_csv(CSV).fill_nan(None); ns=load_builders()
    r_conditions={"full":df.height,"tiktok_age_18_20":df.filter((pl.col("Primary_Platform")=="TikTok")&(pl.col("Age_Group")=="18-20")).height}
    for name in CHARTS:
        spec=ns[f"export_{name}_spec"](df.head(0))
        if spec.get("$schema")!=SCHEMA: raise RuntimeError(f"Schema salah: {name}")
        if spec.get("data")!={"name":"chart_rows"}: raise RuntimeError(f"Data utama salah: {name}")
        if "datasets" in spec or "values" in json.dumps(spec): raise RuntimeError(f"Data tertanam: {name}")
        write_json(HERE/"specs"/f"{name}.vl.json",spec)
    records=[]
    for name in CHARTS:
        required=["group_counts"] if name in ("stress_by_comparison","late_night_numeric_outcomes","outcome_distributions_by_usage") else []
        record={"name":name,"required_datasets":required,"spec_files":{condition:f"specs/{name}.vl.json" for condition in CONDITIONS},"data_files":{},"meta_files":{},"fixture_files":{}}
        for condition in CONDITIONS:
            frame=df if condition=="full" else df.filter((pl.col("Primary_Platform")=="TikTok")&(pl.col("Age_Group")=="18-20"))
            if name=="daily_usage_to_gender_and_device":
                data_frame=ns["summarize_gender_device"](frame)
            elif name=="corr_chart":
                data_frame=ns["summarize_corr"](frame)
            else:
                data_frame=frame.select(columns_for(name))
            payload={"chart":name,"condition":condition,"data_format":"summary" if name in ("daily_usage_to_gender_and_device","corr_chart") else "wide","columns":columns_for(name),"rows":data_frame.to_dicts()}
            data_path=HERE/"data"/f"{name}.{condition}.json";meta_path=HERE/"meta"/f"{name}.{condition}.json";fix_path=HERE/"fixtures"/f"{name}.{condition}.json"
            write_json(data_path,payload);write_json(meta_path,meta_for(name,frame,condition));write_json(fix_path,fixture_for(name,frame,condition,ns))
            record["data_files"][condition]=f"data/{name}.{condition}.json";record["meta_files"][condition]=f"meta/{name}.{condition}.json";record["fixture_files"][condition]=f"fixtures/{name}.{condition}.json"
        record["meta_fields"]=sorted(json.loads((HERE/record["meta_files"]["full"]).read_text(encoding="utf-8")).keys());records.append(record)
    kpi_record={"data_files":{},"meta_files":{},"fixture_files":{}}
    for condition in CONDITIONS:
        frame=df if condition=="full" else df.filter((pl.col("Primary_Platform")=="TikTok")&(pl.col("Age_Group")=="18-20"))
        summary=kpi_summary(frame,df.height)
        data_path=HERE/"data"/f"kpi.{condition}.json";meta_path=HERE/"meta"/f"kpi.{condition}.json";fix_path=HERE/"fixtures"/f"kpi.{condition}.json"
        write_json(data_path,{"component":"kpi","condition":condition,"kpi":summary})
        write_json(meta_path,kpi_meta_for(summary,condition))
        write_json(fix_path,{"component":"kpi","condition":condition,"values":summary})
        kpi_record["data_files"][condition]=f"data/kpi.{condition}.json";kpi_record["meta_files"][condition]=f"meta/kpi.{condition}.json";kpi_record["fixture_files"][condition]=f"fixtures/kpi.{condition}.json"
    kpi_record["meta_fields"]=sorted(json.loads((HERE/kpi_record["meta_files"]["full"]).read_text(encoding="utf-8")).keys())
    manifest=manifest_for(records,kpi_record);write_json(HERE/"manifest.json",manifest);(HERE/"preview"/"index.html").write_text(preview_html(manifest),encoding="utf-8")
    print(json.dumps({"charts":CHARTS,"conditions":r_conditions,"schema":SCHEMA,"non_chart_components":["kpi"]},ensure_ascii=True,indent=2))

if __name__=="__main__":
    main()
    subprocess.run([sys.executable, str(HERE / "check_spec_fields.py")], check=True)
