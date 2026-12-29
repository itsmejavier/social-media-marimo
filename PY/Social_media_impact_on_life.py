import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import numpy as np
    import polars as pl
    import altair as alt
    import json
    import os
    import uuid
    from datetime import datetime

    return alt, json, mo, os, pl


@app.cell
def _(mo):
    mo.vstack([
        mo.Html("<h1>Impact of Social Media on Life</h1>"),
        mo.Html("<p>This dashboard explores associations between social-media usage patterns and life outcomes in the Kaggle survey dataset. Use the filters to compare subgroups; the results are descriptive and do not establish causality.</p>"),
    ])


@app.cell
def _(os):
    current_dir = os.path.dirname(os.path.abspath(__file__))
    return (current_dir,)


@app.cell
def _(current_dir, os, pl):
    clean_df = pl.read_csv(
        os.path.join(current_dir, "..", "CSV", "Social_media_impact_on_life_clean.csv")
    ).fill_nan(None)

    clean_df
    return (clean_df,)


@app.cell
def _(clean_df, mo):
    platform = mo.ui.multiselect(
        options=sorted(clean_df["Primary_Platform"].unique().to_list()),
        value=sorted(clean_df["Primary_Platform"].unique().to_list()),
        label="Primary Platform",
    )
    return (platform,)


@app.cell
def _(clean_df, mo):
    # cell A: widget
    academic_level = mo.ui.multiselect(
        options=sorted(clean_df["Academic_Level"].unique().to_list()),
        value=sorted(clean_df["Academic_Level"].unique().to_list()),
        label="Academic Level",
    )
    return (academic_level,)


@app.cell
def _(clean_df, mo):
    # cell A: widget
    gender = mo.ui.multiselect(
        options=sorted(clean_df["Gender"].unique().to_list()),
        value=sorted(clean_df["Gender"].unique().to_list()),
        label="Gender",
    )
    return (gender,)


@app.cell
def _(clean_df, mo):
    # cell A: widget
    device_type = mo.ui.multiselect(
        options=sorted(clean_df["Device_Type"].unique().to_list()),
        value=sorted(clean_df["Device_Type"].unique().to_list()),
        label="Device Type",
    )
    return (device_type,)


@app.cell
def _(clean_df, mo):
    # cell A: widget
    age_group = mo.ui.multiselect(
        options=sorted(clean_df["Age_Group"].unique().to_list()),
        value=sorted(clean_df["Age_Group"].unique().to_list()),
        label="Age Group",
    )
    return (age_group,)


@app.cell
def _(clean_df, mo):
    # cell A: widget
    daily_usage_cat = mo.ui.multiselect(
        options=sorted(clean_df["Daily_Usage_Category"].unique().to_list()),
        value=sorted(clean_df["Daily_Usage_Category"].unique().to_list()),
        label="Daily Usage Category",
    )
    return (daily_usage_cat,)


@app.cell
def _(clean_df, mo):
    # cell A: widget
    late_night_usage = mo.ui.multiselect(
        options=sorted(clean_df["Late_Night_Usage"].unique().to_list()),
        value=sorted(clean_df["Late_Night_Usage"].unique().to_list()),
        label="Late Night Usage",
    )
    return (late_night_usage,)


@app.cell
def _(
    academic_level,
    age_group,
    clean_df,
    daily_usage_cat,
    device_type,
    gender,
    late_night_usage,
    pl,
    platform,
):
    def pilih(kolom, widget):
        # kalau widget dikosongkan, dimensi ini tidak membatasi data
        return pl.col(kolom).is_in(widget.value) if widget.value else pl.lit(True)

    filtered_df = clean_df.filter(
        pilih("Primary_Platform", platform)
        & pilih("Academic_Level", academic_level)
        & pilih("Gender", gender)
        & pilih("Device_Type", device_type)
        & pilih("Age_Group", age_group)
        & pilih("Daily_Usage_Category", daily_usage_cat)
        & pilih("Late_Night_Usage", late_night_usage)
    )
    return (filtered_df,)


@app.cell
def _(
    academic_level,
    age_group,
    daily_usage_cat,
    device_type,
    gender,
    late_night_usage,
    mo,
    platform,
):
    mo.accordion(
        {
            "Filter": mo.vstack(
                [
                platform, academic_level, gender,
                device_type, age_group, daily_usage_cat, late_night_usage
                ]
            )
        }
    )


@app.cell
def _(filtered_df):
    filtered_df


@app.cell
def _(clean_df, current_dir, filtered_df, json, mo, os, pl):
    def kpi():
        def fmt(x, nd=2, unit=""):
            return "-" if x is None or x != x else f"{x:.{nd}f}{unit}"

        n = filtered_df.height
        stress = filtered_df["Perceived_Stress_Score"].drop_nulls().drop_nans()
        gpa = filtered_df["Academic_Performance_GPA"].drop_nulls().drop_nans()
        benef = (
            filtered_df.filter(pl.col("Overall_Impact") == "Beneficial").height * 100 / n
            if n else None
        )

        kpi_data = {
            "records": n,
            "total_records": clean_df.height,
            "daily_usage": {
                "mean": filtered_df["Daily_Usage_Hours"].mean(),
                "median": filtered_df["Daily_Usage_Hours"].median(),
            },
            "stress": {"mean": stress.mean(), "n_valid": len(stress), "n_total": n},
            "gpa": {"mean": gpa.mean(), "n_valid": len(gpa), "n_total": n},
            "beneficial_pct": benef,
        }

        with open(
            os.path.join(current_dir, "..", "JSON", "kpi_summary.json"),
            "w", encoding="utf-8"
        ) as f:
            json.dump(kpi_data, f, indent=2, ensure_ascii=False)

        kpi_stack = mo.hstack([
            mo.stat(value=f"{n:,}", label="Records",
                    caption=f"of {clean_df.height:,}", bordered=True),
            mo.stat(value=fmt(filtered_df["Daily_Usage_Hours"].mean(), 2, " hours"),
                    label="Average Daily Usage",
                    caption=f"median {fmt(filtered_df['Daily_Usage_Hours'].median(), 2, ' hours')}",
                    bordered=True),
            mo.stat(value=fmt(stress.mean()), label="Average of Perceived Stress Score",
                    caption=f"n = {len(stress):,} of {n:,}", bordered=True),
            mo.stat(value=fmt(gpa.mean()), label="Average GPA",
                    caption=f"n = {len(gpa):,} of {n:,}", bordered=True),
            mo.stat(value=fmt(benef, 1, "%"), label="Beneficial Share", bordered=True),
        ], justify="start", gap=1, wrap=True)

        return kpi_stack

    kpi()


@app.cell
def _(clean_df, mo):
    _total = clean_df.height
    _stress_missing = clean_df["Perceived_Stress_Score"].null_count()
    _gpa_missing = clean_df["Academic_Performance_GPA"].null_count()
    _daily_max = clean_df["Daily_Usage_Hours"].max()
    _gpa_max = clean_df["Academic_Performance_GPA"].max()
    _sleep_min = clean_df["Sleep_Duration_Hours"].min()

    mo.md(
        f"## Notes and Limitations\n\n- **Source:** Kaggle survey dataset *Impact of Social Media on Life*.\n- **Coverage:** {_total:,} records. Missing values are not imputed: Perceived Stress Score has {_stress_missing:,} missing values and Academic Performance GPA has {_gpa_missing:,} missing values.\n- **Interpretation:** Patterns shown are associations in the survey data, not evidence that social-media usage causes an outcome.\n- **Study limitations:** Survey responses may contain self-report and sampling bias; subgroup sizes are limited and should be interpreted cautiously.\n- **Values that may reflect instrument or dataset bounds:** Daily usage reaches {_daily_max:.1f} hours, GPA reaches {_gpa_max:.1f}, and sleep duration is as low as {_sleep_min:.1f} hours. These observed extrema may indicate capped or bounded measurements; they are not proof of a causal or population-wide limit."
    )


@app.cell
def _(filtered_df, mo):
    mo.ui.data_explorer(filtered_df)


@app.cell
def _(filtered_df):
    filtered_df["Academic_Performance_GPA"].drop_nulls().drop_nans()


@app.cell
def _(alt, pl):
    CHART_WIDTH = 800
    SCATTER_HEIGHT = 200
    BAR_HEIGHT = 250
    FACET_ROW_HEIGHT = 75
    OUTCOME_FACET_ROW_HEIGHT = 150
    COUNT_PANEL_HEIGHT = 100
    HEATMAP_SIZE = 500
    PAD = 8
    SMALL_N = 30
    TITLE_ANCHOR = "middle"

    IMPACT_ORDER = ["Beneficial", "Neutral", "Negative"]
    IMPACT_RANGE = ["#2171b5", "#969696", "#cb181d"]
    USAGE_ORDER = ["<3 hours", "3-<5 hours", "5-<7 hours", "7-<10 hours", "10+ hours"]
    LATE_NIGHT_ORDER = ["No", "Yes"]
    COMPARISON_ORDER = ["Never", "Rarely", "Sometimes", "Frequently", "Always"]
    GENDER_ORDER = ["Female", "Male", "Non-Binary", "Prefer not to say"]
    DEVICE_ORDER = ["Smartphone", "Tablet", "Laptop/PC"]
    ACADEMIC_ORDER = ["High School", "Undergraduate", "Postgraduate"]
    OUTCOME_ORDER = [
        ("Sleep_Duration_Hours", "Sleep Duration (hours)"),
        ("Mental_Health_Index", "Mental Health Index"),
        ("Perceived_Stress_Score", "Perceived Stress Score"),
        ("Academic_Performance_GPA", "Academic Performance (GPA)"),
    ]

    def chart_title(text, subtitle=None):
        return alt.TitleParams(text=text, subtitle=subtitle, anchor=TITLE_ANCHOR)

    def valid_n(df, col):
        return int(df.select(pl.col(col).drop_nulls().drop_nans().len()).item())

    def n_subtitle(df, valid_columns=None, caveat=None):
        lines = []
        if caveat:
            lines.append(caveat)
        total_n = df.height
        if valid_columns:
            labels = [f"{label.split(' (')[0]} {valid_n(df, col):,}" for col, label in valid_columns]
            lines.append(f"Valid n (of {total_n:,}): " + "; ".join(labels))
        else:
            lines.append(f"n = {total_n:,}")
        return lines

    def small_n_flag(n):
        return "; SMALL n" if n < SMALL_N else ""

    def group_label(name, n):
        return f"{name} (n = {n:,})" + small_n_flag(n)

    return (
        ACADEMIC_ORDER,
        BAR_HEIGHT,
        CHART_WIDTH,
        COMPARISON_ORDER,
        COUNT_PANEL_HEIGHT,
        DEVICE_ORDER,
        FACET_ROW_HEIGHT,
        GENDER_ORDER,
        HEATMAP_SIZE,
        IMPACT_ORDER,
        IMPACT_RANGE,
        LATE_NIGHT_ORDER,
        OUTCOME_FACET_ROW_HEIGHT,
        OUTCOME_ORDER,
        PAD,
        SCATTER_HEIGHT,
        SMALL_N,
        USAGE_ORDER,
        chart_title,
        group_label,
        n_subtitle,
        valid_n,
    )


@app.cell
def _(mo):
    mo.md("""
    ## Overview
    """)


@app.cell
def _(BAR_HEIGHT, CHART_WIDTH, PAD, alt, chart_title, filtered_df, n_subtitle):
    def build_usage_hist(df, *, data=None, title=None):
        source = df if data is None else data
        hover = alt.selection_point(on='pointerover', clear='pointerout')
        chart = alt.Chart(source).mark_bar(color='#f65840').encode(
            x=alt.X(field="Daily_Usage_Hours", type='quantitative', bin=alt.Bin(maxbins=20), title="Daily Usage (hours)"),
            y=alt.Y(field="Daily_Usage_Hours", aggregate='count', type='quantitative', title="Count of Records"),
            tooltip=[
                alt.Tooltip(field="Daily_Usage_Hours", type='quantitative', bin=alt.Bin(maxbins=20), title="Daily Usage (hours)"),
                alt.Tooltip(field="Daily_Usage_Hours", aggregate='count', type='quantitative', title="Count of Records")
            ],
            opacity=alt.condition(hover, alt.value(1), alt.value(0.75))
        ).properties(
            height=BAR_HEIGHT,
            width=CHART_WIDTH,
            padding=PAD,
            config={'axis': {'grid': True}}
        ).configure(
            background='transparent',
        ).configure_axis(
            gridOpacity=0.25
        ).add_params(hover)
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def usage_hist():
        return build_usage_hist(
            filtered_df,
            title=chart_title("Daily Usage Hours Distribution", n_subtitle(filtered_df)),
        )

    def export_usage_hist_spec(df):
        return build_usage_hist(df, data=alt.NamedData(name="chart_rows")).to_dict(validate=True)

    usage_hist()


@app.cell(expand_output=True)
def _(
    HEATMAP_SIZE,
    PAD,
    SMALL_N,
    alt,
    chart_title,
    filtered_df,
    n_subtitle,
    pl,
):
    def summarize_corr(df):
        numeric_cols = [
            "Age",
            "Daily_Usage_Hours",
            "Weekend_Extra_Hours",
            "Sleep_Duration_Hours",
            "Sleep_Quality_Score",
            "Perceived_Stress_Score",
            "Mental_Health_Index",
            "Academic_Performance_GPA",
        ]
        numeric_labels = [
            "Age",
            "Daily Usage (hours)",
            "Weekend Extra Hours",
            "Sleep Duration (hours)",
            "Sleep Quality Score",
            "Perceived Stress Score",
            "Mental Health Index",
            "Academic Performance (GPA)",
        ]
        numeric_df = df.select(numeric_cols).to_pandas()
        numeric_df.columns = numeric_labels
        corr = (
            numeric_df[numeric_labels]
            .corr()
            .rename_axis("row")
            .reset_index()
            .melt("row", var_name="column", value_name="r")
        )
        valid_mask = numeric_df[numeric_labels].notna().astype("int64")
        pairwise_n = (
            valid_mask.T.dot(valid_mask)
            .rename_axis("row")
            .reset_index()
            .melt("row", var_name="column", value_name="pairwise_n")
        )
        corr = corr.merge(pairwise_n, on=["row", "column"], how="left")
        corr["label"] = corr["r"].map(
            lambda value: "n/a"
            if value is None or value != value
            else f"{value:.2f}"
        )
        corr["r"] = corr["r"].where(corr["r"].notna(), None)
        corr = corr[["row", "column", "r", "pairwise_n", "label"]]
        return pl.from_pandas(corr, nan_to_null=True)

    def build_corr_chart(df, *, data=None, title=None):
        source = df if data is None else data
        numeric_labels = [
            "Age",
            "Daily Usage (hours)",
            "Weekend Extra Hours",
            "Sleep Duration (hours)",
            "Sleep Quality Score",
            "Perceived Stress Score",
            "Mental Health Index",
            "Academic Performance (GPA)",
        ]
        hover = alt.selection_point(on="pointerover", clear="pointerout")
        corr_chart = (
            alt.Chart(source)
            .mark_rect()
            .encode(
                x=alt.X("column:N", sort=numeric_labels, title=None),
                y=alt.Y("row:N", sort=numeric_labels, title=None),
                color=alt.Color(
                    "r:Q",
                    title="Correlation Coefficient",
                    scale=alt.Scale(domain=[-1, 1], scheme="purpleorange"),
                ),
                tooltip=[
                    alt.Tooltip("row:N", title="Row"),
                    alt.Tooltip("column:N", title="Column"),
                    alt.Tooltip("label:N", title="Correlation Coefficient"),
                    alt.Tooltip("pairwise_n:Q", title="Pairwise Valid n", format=",d"),
                ],
                opacity=alt.condition(hover, alt.value(1), alt.value(0.75)),
            )
            .properties(
                height=HEATMAP_SIZE,
                width=HEATMAP_SIZE,
                padding=PAD,
                config={"axis": {"grid": True}},
            )
            .configure(background="transparent")
            .configure_axis(gridOpacity=0.25)
            .add_params(hover)
        )
        if title is not None:
            corr_chart = corr_chart.properties(title=title)
        return corr_chart

    def corr_chart():
        correlation_caveat = (
            "Pearson correlation; pairwise valid n is shown in each tooltip; "
            "observational data, not causal evidence."
        )
        if filtered_df.height < SMALL_N:
            correlation_caveat += " Correlation may be unstable when n < 30."
        return build_corr_chart(
            summarize_corr(filtered_df),
            title=chart_title(
                "Correlation Matrix",
                n_subtitle(filtered_df, caveat=correlation_caveat),
            ),
        )

    def export_corr_chart_spec(df):
        return build_corr_chart(
            summarize_corr(df), data=alt.NamedData(name="chart_rows")
        ).to_dict(validate=True)

    corr_chart()


@app.cell
def _(mo):
    mo.md("""
    ## Usage and Outcomes
    """)


@app.cell
def _(CHART_WIDTH, SCATTER_HEIGHT, alt, filtered_df):

    def build_daily_usage_gpa_relation(df, *, data=None, title=None):
        brush = alt.selection_interval()
        gpa = df['Academic_Performance_GPA'].drop_nulls().drop_nans()
        _chart_0 = alt.Chart(data if data is not None else df).mark_circle(size=24, opacity=0.3).encode(x=alt.X(field='Academic_Performance_GPA', type='quantitative', title='Academic Performance (GPA)', scale=alt.Scale(zero=False, nice=True, padding=8)), y=alt.Y(field='Daily_Usage_Hours', type='quantitative', title='Daily Usage (hours)', stack=False), color=alt.when(brush).then(alt.Color(field='Age', title='Age (years)', type='quantitative', scale={'scheme': 'reds'}, legend=alt.Legend(type='gradient', gradientOpacity=1, tickMinStep=1))).otherwise(alt.value('lightgray')), tooltip=[alt.Tooltip(field='Academic_Performance_GPA', format=',.2f', title='Academic Performance (GPA)'), alt.Tooltip(field='Daily_Usage_Hours', format=',.2f', title='Daily Usage (hours)'), alt.Tooltip(field='Age', title='Age (years)', format=',.0f'), alt.Tooltip(field='Primary_Platform', title='Primary Platform')]).add_params(brush).properties(width=CHART_WIDTH, height=SCATTER_HEIGHT)
        if title is not None:
            _chart_0 = _chart_0.properties(title=title)
        trend = alt.Chart(data if data is not None else df).transform_loess('Academic_Performance_GPA', 'Daily_Usage_Hours', bandwidth=0.5).mark_line(size=3, color='#7e0c11').encode(x=alt.X('Academic_Performance_GPA:Q'), y=alt.Y('Daily_Usage_Hours:Q'))
        _chart_1 = alt.layer(_chart_0, trend)
        _chart_2 = alt.Chart(data if data is not None else df).mark_bar(size=20).encode(y=alt.Y(field='Primary_Platform', title='Primary Platform', type='nominal', scale=alt.Scale(scheme='reds')), color=alt.Color(field='Primary_Platform', title='Primary Platform', type='nominal', scale={'scheme': 'reds'}, legend=None), x=alt.X(field='Primary_Platform', aggregate='count', type='nominal', scale=alt.Scale(scheme='reds')), tooltip=[alt.Tooltip(field='Primary_Platform', title='Count of Records', aggregate='count')]).transform_filter(brush).properties(width=CHART_WIDTH)
        daily_usage_gpa_relation = (_chart_1 & _chart_2).properties(config={'axis': {'grid': True}}).configure(background='transparent').configure_axis(gridOpacity=0.25)
        return daily_usage_gpa_relation

    def daily_usage_gpa_relation(df):
        gpa = df['Academic_Performance_GPA'].drop_nulls().drop_nans()
        return build_daily_usage_gpa_relation(df, title=alt.TitleParams(text='Daily Usage and Academic Performance', subtitle=f'Observational association; not evidence of causality. n = {len(gpa):,} of {df.height:,} (records without GPA excluded). LOESS trend line.'))

    def export_daily_usage_gpa_relation_spec(df):
        return build_daily_usage_gpa_relation(df, data=alt.NamedData(name='chart_rows'), title=None).to_dict(validate=True)
    daily_usage_gpa_relation(filtered_df)


@app.cell
def _(CHART_WIDTH, SCATTER_HEIGHT, alt, filtered_df):

    def build_daily_usage_sleep_duration_relation(df, *, data=None, title=None):
        brush = alt.selection_interval()
        _chart_0 = alt.Chart(data if data is not None else df).mark_circle(size=24, opacity=0.3).encode(x=alt.X(field='Sleep_Duration_Hours', type='quantitative', title='Sleep Duration (hours)', scale=alt.Scale(zero=False, nice=True, padding=8)), y=alt.Y(field='Daily_Usage_Hours', type='quantitative', title='Daily Usage (hours)', stack=False), color=alt.when(brush).then(alt.Color(field='Age', title='Age (years)', type='quantitative', scale={'scheme': 'reds'}, legend=alt.Legend(type='gradient', gradientOpacity=1, tickMinStep=1))).otherwise(alt.value('lightgray')), tooltip=[alt.Tooltip(field='Sleep_Duration_Hours', format=',.2f', title='Sleep Duration (hours)'), alt.Tooltip(field='Daily_Usage_Hours', format=',.2f', title='Daily Usage (hours)'), alt.Tooltip(field='Age', title='Age (years)')]).add_params(brush).properties(height=SCATTER_HEIGHT, width=CHART_WIDTH)
        if title is not None:
            _chart_0 = _chart_0.properties(title=title)
        trend = alt.Chart(data if data is not None else df).transform_loess('Sleep_Duration_Hours', 'Daily_Usage_Hours', bandwidth=0.5).mark_line(size=3, color='#7e0c11').encode(x=alt.X('Sleep_Duration_Hours:Q'), y=alt.Y('Daily_Usage_Hours:Q'))
        _chart_1 = alt.layer(_chart_0, trend)
        _chart_2 = alt.Chart(data if data is not None else df).mark_bar(size=20).encode(y=alt.Y(field='Age', title='Age (years)', type='nominal', scale=alt.Scale(scheme='reds', reverse=True)), color=alt.Color(field='Age', type='nominal', scale={'scheme': 'reds'}, legend=None), x=alt.X(field='Age', aggregate='count', type='nominal', scale={'scheme': 'reds'}), tooltip=[alt.Tooltip(field='Age', title='Count of Records', aggregate='count')]).transform_filter(brush).properties(width=CHART_WIDTH)
        daily_usage_sleep_duration_relation = (_chart_1 & _chart_2).properties(config={'axis': {'grid': True}}).configure(background='transparent').configure_axis(gridOpacity=0.25)
        return daily_usage_sleep_duration_relation

    def daily_usage_sleep_duration_relation(df):
        return build_daily_usage_sleep_duration_relation(df, title=alt.TitleParams(text='Daily Usage and Sleep Duration', subtitle=f'Observational association; not evidence of causality. n = {df.height:,}. LOESS trend line for all records.'))

    def export_daily_usage_sleep_duration_relation_spec(df):
        return build_daily_usage_sleep_duration_relation(df, data=alt.NamedData(name='chart_rows'), title=None).to_dict(validate=True)
    daily_usage_sleep_duration_relation(filtered_df)


@app.cell
def _(CHART_WIDTH, SCATTER_HEIGHT, alt, filtered_df):

    def build_daily_usage_mental_health_relation(df, *, data=None, title=None):
        brush = alt.selection_interval()
        _chart_0 = alt.Chart(data if data is not None else df).mark_circle(size=24, opacity=0.3).encode(x=alt.X(field='Mental_Health_Index', type='quantitative', title='Mental Health Index', scale=alt.Scale(zero=False, nice=True, padding=8)), y=alt.Y(field='Daily_Usage_Hours', type='quantitative', title='Daily Usage (hours)', stack=False), color=alt.when(brush).then(alt.Color(field='Age', title='Age (years)', type='quantitative', scale={'scheme': 'reds'}, legend=alt.Legend(type='gradient', gradientOpacity=1, tickMinStep=1))).otherwise(alt.value('lightgray')), tooltip=[alt.Tooltip(field='Mental_Health_Index', format=',.0f', title='Mental Health Index'), alt.Tooltip(field='Daily_Usage_Hours', format=',.2f', title='Daily Usage (hours)'), alt.Tooltip(field='Age', title='Age (years)')]).add_params(brush).properties(height=SCATTER_HEIGHT, width=CHART_WIDTH)
        if title is not None:
            _chart_0 = _chart_0.properties(title=title)
        trend = alt.Chart(data if data is not None else df).transform_loess('Mental_Health_Index', 'Daily_Usage_Hours', bandwidth=0.5).mark_line(size=3, color='#7e0c11').encode(x=alt.X('Mental_Health_Index:Q'), y=alt.Y('Daily_Usage_Hours:Q'))
        _chart_1 = alt.layer(_chart_0, trend)
        _chart_2 = alt.Chart(data if data is not None else df).mark_bar(size=20).encode(y=alt.Y(field='Age', title='Age (years)', type='nominal', scale=alt.Scale(scheme='reds', reverse=True)), color=alt.Color(field='Age', type='nominal', scale={'scheme': 'reds'}, legend=None), x=alt.X(field='Age', aggregate='count', type='nominal', scale={'scheme': 'reds'}), tooltip=[alt.Tooltip(field='Age', title='Count of Records', aggregate='count')]).transform_filter(brush).properties(width=CHART_WIDTH)
        daily_usage_mental_health_relation = (_chart_1 & _chart_2).properties(config={'axis': {'grid': True}}).configure(background='transparent').configure_axis(gridOpacity=0.25)
        return daily_usage_mental_health_relation

    def daily_usage_mental_health_relation(df):
        return build_daily_usage_mental_health_relation(df, title=alt.TitleParams(text='Daily Usage and Mental Health Index', subtitle=f'Observational association; not evidence of causality. n = {df.height:,}. LOESS trend line for all records.'))

    def export_daily_usage_mental_health_relation_spec(df):
        return build_daily_usage_mental_health_relation(df, data=alt.NamedData(name='chart_rows'), title=None).to_dict(validate=True)
    daily_usage_mental_health_relation(filtered_df)


@app.cell
def _(
    BAR_HEIGHT,
    CHART_WIDTH,
    IMPACT_ORDER,
    IMPACT_RANGE,
    PAD,
    USAGE_ORDER,
    alt,
    chart_title,
    filtered_df,
    n_subtitle,
):
    def build_impact_by_usage(df, *, data=None, title=None):
        source = df if data is None else data
        usage_order = USAGE_ORDER
        impact_order = IMPACT_ORDER
        impact_colors = IMPACT_RANGE
        hover = alt.selection_point(on='pointerover', clear='pointerout')
        chart = alt.Chart(source).transform_aggregate(
            Count='count()',
            groupby=["Daily_Usage_Category", "Overall_Impact"]
        ).transform_joinaggregate(
            Total='sum(Count)',
            groupby=["Daily_Usage_Category"]
        ).transform_calculate(
            Percentage='datum.Count / datum.Total'
        ).mark_bar().encode(
            y=alt.Y("Daily_Usage_Category:N", sort=usage_order, title="Daily Usage Category"),
            x=alt.X("Count:Q", stack="normalize", axis=alt.Axis(format="%"), title="Share"),
            color=alt.Color("Overall_Impact:N", sort=impact_order, title="Overall Impact",
                            scale=alt.Scale(domain=impact_order, range=impact_colors)),
            tooltip=[
                alt.Tooltip("Daily_Usage_Category:N", title="Daily Usage Category"),
                alt.Tooltip("Overall_Impact:N", title="Overall Impact"),
                alt.Tooltip("Count:Q", title="Count of Records"),
                alt.Tooltip("Percentage:Q", title="Percentage", format=".1%"),
            ],
            opacity=alt.condition(hover, alt.value(1), alt.value(0.75))
        ).properties(
            height=BAR_HEIGHT,
            width=CHART_WIDTH,
            padding=PAD,
            config={'axis': {'grid': True}}
        ).configure(
            background='transparent',
        ).configure_axis(gridOpacity=0.25).add_params(hover)
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def impact_by_usage():
        return build_impact_by_usage(
            filtered_df,
            title=chart_title("Overall Impact by Daily Usage Category", n_subtitle(filtered_df, caveat="Compared by daily usage category; observational data, not causal evidence.")),
        )

    def export_impact_by_usage_spec(df):
        return build_impact_by_usage(df, data=alt.NamedData(name="chart_rows")).to_dict(validate=True)

    impact_by_usage()


@app.cell
def _(
    CHART_WIDTH,
    OUTCOME_FACET_ROW_HEIGHT,
    OUTCOME_ORDER,
    PAD,
    USAGE_ORDER,
    alt,
    chart_title,
    filtered_df,
    group_label,
    n_subtitle,
    pl,
    valid_n,
):
    def build_outcome_distributions_by_usage(df, *, data=None, lookup_data=None, title=None):
        outcome_fields = [column for column, _label in OUTCOME_ORDER]
        outcome_order = [label for _column, label in OUTCOME_ORDER]
        count_records = []
        for group_order, usage_label in enumerate(USAGE_ORDER):
            group = df.filter(pl.col("Daily_Usage_Category") == usage_label)
            for column, outcome_label in OUTCOME_ORDER:
                group_n = valid_n(group, column)
                count_records.append({
                    "Lookup_Key": f"{outcome_label}|{usage_label}",
                    "Group_Label": group_label(usage_label, group_n),
                    "Group_Order": group_order,
                })
        count_df = pl.DataFrame(count_records)
        lookup = count_df if lookup_data is None else lookup_data
        source = df if data is None else data
        chart = (
            alt.Chart(source)
            .transform_fold(outcome_fields, as_=["Outcome", "Value"])
            .transform_calculate(
                Outcome_Label=(
                    "datum.Outcome === 'Sleep_Duration_Hours' ? 'Sleep Duration (hours)' : "
                    "datum.Outcome === 'Mental_Health_Index' ? 'Mental Health Index' : "
                    "datum.Outcome === 'Perceived_Stress_Score' ? 'Perceived Stress Score' : "
                    "'Academic Performance (GPA)'"
                ),
                Lookup_Key="datum.Outcome_Label + '|' + datum.Daily_Usage_Category",
            )
            .transform_lookup(
                lookup="Lookup_Key",
                from_=alt.LookupData(
                    data=lookup,
                    key="Lookup_Key",
                    fields=["Group_Label", "Group_Order"],
                ),
            )
            .transform_filter("isValid(datum.Value) && !isNaN(datum.Value)")
            .mark_boxplot(size=24)
            .encode(
                x=alt.X("Value:Q", title="Outcome Value", scale=alt.Scale(zero=False)),
                y=alt.Y("Group_Label:N", sort=alt.EncodingSortField(field="Group_Order", op="min", order="ascending"), title="Daily Usage Category"),
                row=alt.Row("Outcome_Label:N", sort=outcome_order, title=None),
                color=alt.Color("Daily_Usage_Category:N", sort=USAGE_ORDER, title="Daily Usage Category", scale=alt.Scale(scheme="reds"), legend=None),
                detail=alt.Detail("Group_Order:Q"),
                tooltip=[
                    alt.Tooltip("Outcome_Label:N", title="Outcome"),
                    alt.Tooltip("Group_Label:N", title="Daily Usage Category"),
                    alt.Tooltip("Value:Q", title="Value", format=",.2f"),
                ],
            )
            .properties(height=OUTCOME_FACET_ROW_HEIGHT, width=CHART_WIDTH, padding=PAD)
            .resolve_scale(x="independent", y="independent")
            .configure(background="transparent")
            .configure_axis(gridOpacity=0.25)
        )
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def outcome_distributions_by_usage():
        subtitle = n_subtitle(
            filtered_df,
            valid_columns=OUTCOME_ORDER,
            caveat="Compared by daily usage category; observational data, not causal evidence.",
        )
        return build_outcome_distributions_by_usage(
            filtered_df,
            title=chart_title("Outcome Distributions by Daily Usage Category", subtitle),
        )

    def export_outcome_distributions_by_usage_spec(df):
        return build_outcome_distributions_by_usage(
            df,
            data=alt.NamedData(name="chart_rows"),
            lookup_data=alt.NamedData(name="group_counts"),
            title=None,
        ).to_dict(validate=True)

    outcome_distributions_by_usage()


@app.cell
def _(mo):
    mo.md("""
    ## Late-Night Usage
    """)


@app.cell
def _(
    BAR_HEIGHT,
    CHART_WIDTH,
    IMPACT_ORDER,
    IMPACT_RANGE,
    LATE_NIGHT_ORDER,
    alt,
    chart_title,
    filtered_df,
    n_subtitle,
):
    def build_late_night_impact(df, *, data=None, title=None):
        source = df if data is None else data
        impact_order = IMPACT_ORDER
        impact_colors = IMPACT_RANGE
        late_night_order = LATE_NIGHT_ORDER

        hover = alt.selection_point(on="pointerover", clear="pointerout")

        chart = (
            alt.Chart(source)
            .transform_calculate(
                Late_Night_Label="datum.Late_Night_Usage ? 'Yes' : 'No'"
            )
            .transform_aggregate(
                Count="count()",
                groupby=["Late_Night_Label", "Overall_Impact"],
            )
            .transform_joinaggregate(
                Total="sum(Count)",
                groupby=["Late_Night_Label"],
            )
            .transform_calculate(
                Percentage="datum.Count / datum.Total"
            )
            .mark_bar()
            .encode(
                y=alt.Y(
                    "Late_Night_Label:N",
                    sort=late_night_order,
                    title="Late-Night Usage",
                ),
                x=alt.X(
                    "Count:Q",
                    stack="normalize",
                    axis=alt.Axis(format="%"),
                    title="Share",
                ),
                color=alt.Color(
                    "Overall_Impact:N",
                    sort=impact_order,
                    title="Overall Impact",
                    scale=alt.Scale(
                        domain=impact_order,
                        range=impact_colors,
                    ),
                ),
                tooltip=[
                    alt.Tooltip("Late_Night_Label:N", title="Late-Night Usage"),
                    alt.Tooltip("Overall_Impact:N", title="Overall Impact"),
                    alt.Tooltip("Total:Q", title="Group n", aggregate="max", format=",d"),
                    alt.Tooltip("Count:Q", title="Count of Records"),
                    alt.Tooltip(
                        "Percentage:Q",
                        title="Percentage",
                        format=".1%",
                    ),
                ],
                opacity=alt.condition(hover, alt.value(1), alt.value(0.75))
            )
            .properties(
                height=BAR_HEIGHT,
                width=CHART_WIDTH,
            )
            .configure(
                background="transparent",
            )
            .configure_axis(
                gridOpacity=0.25,
            )
            .add_params(
                hover
            )
        )
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def late_night_impact():
        return build_late_night_impact(
            filtered_df,
            title=chart_title(
                "Overall Impact Compared by Late-Night Usage",
                n_subtitle(
                    filtered_df,
                    caveat="Compared by late-night usage; observational data, not causal evidence.",
                ),
            ),
        )

    def export_late_night_impact_spec(df):
        return build_late_night_impact(
            df,
            data=alt.NamedData(name="chart_rows"),
        ).to_dict(validate=True)

    late_night_impact()


@app.cell
def _(
    CHART_WIDTH,
    FACET_ROW_HEIGHT,
    LATE_NIGHT_ORDER,
    OUTCOME_ORDER,
    PAD,
    alt,
    chart_title,
    filtered_df,
    group_label,
    n_subtitle,
    pl,
    valid_n,
):
    def build_late_night_numeric_outcomes(
        df,
        *,
        data=None,
        lookup_data=None,
        title=None,
    ):
        outcome_fields = [column for column, _label in OUTCOME_ORDER]
        outcome_order = [label for _column, label in OUTCOME_ORDER]
        source = df if data is None else data

        count_records = []
        for group_order, late_label in enumerate(LATE_NIGHT_ORDER):
            late_value = late_label == "Yes"
            group = df.filter(pl.col("Late_Night_Usage") == late_value)
            for column, outcome_label in OUTCOME_ORDER:
                group_n = valid_n(group, column)
                count_records.append(
                    {
                        "Lookup_Key": f"{outcome_label}|{late_label}",
                        "Group_Label": group_label(late_label, group_n),
                        "Group_Order": group_order,
                    }
                )
        count_df = pl.DataFrame(count_records)
        lookup_source = count_df if lookup_data is None else lookup_data

        chart = (
            alt.Chart(source)
            .transform_fold(outcome_fields, as_=["Outcome", "Value"])
            .transform_calculate(
                Outcome_Label=(
                    "datum.Outcome === 'Sleep_Duration_Hours' ? 'Sleep Duration (hours)' : "
                    "datum.Outcome === 'Mental_Health_Index' ? 'Mental Health Index' : "
                    "datum.Outcome === 'Perceived_Stress_Score' ? 'Perceived Stress Score' : "
                    "'Academic Performance (GPA)'"
                ),
                Late_Night_Label="datum.Late_Night_Usage ? 'Yes' : 'No'",
                Lookup_Key="datum.Outcome_Label + '|' + datum.Late_Night_Label",
            )
            .transform_lookup(
                lookup="Lookup_Key",
                from_=alt.LookupData(
                    data=lookup_source,
                    key="Lookup_Key",
                    fields=["Group_Label", "Group_Order"],
                ),
            )
            .transform_filter("isValid(datum.Value) && !isNaN(datum.Value)")
            .mark_boxplot(size=24)
            .encode(
                x=alt.X("Value:Q", title="Outcome Value", scale=alt.Scale(zero=False)),
                y=alt.Y(
                    "Group_Label:N",
                    sort=alt.EncodingSortField(field="Group_Order", order="ascending"),
                    title="Late-Night Usage",
                ),
                row=alt.Row("Outcome_Label:N", sort=outcome_order, title=None),
                color=alt.Color(
                    "Late_Night_Label:N",
                    sort=LATE_NIGHT_ORDER,
                    title="Late-Night Usage",
                    scale=alt.Scale(scheme="reds"),
                    legend=None,
                ),
                tooltip=[
                    alt.Tooltip("Outcome_Label:N", title="Outcome"),
                    alt.Tooltip("Late_Night_Label:N", title="Late-Night Usage"),
                    alt.Tooltip("Value:Q", title="Value", format=",.2f"),
                ],
            )
            .properties(
                height=FACET_ROW_HEIGHT,
                width=CHART_WIDTH,
                padding=PAD,
            )
            .resolve_scale(x="independent", y="independent")
            .configure(background="transparent")
            .configure_axis(gridOpacity=0.25)
        )
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def late_night_numeric_outcomes():
        subtitle = n_subtitle(
            filtered_df,
            valid_columns=OUTCOME_ORDER,
            caveat=(
                "Compared by late-night usage; observational data, not causal evidence."
            ),
        )
        return build_late_night_numeric_outcomes(
            filtered_df,
            title=chart_title("Outcomes Compared by Late-Night Usage", subtitle),
        )

    def export_late_night_numeric_outcomes_spec(df):
        return build_late_night_numeric_outcomes(
            df,
            data=alt.NamedData(name="chart_rows"),
            lookup_data=alt.NamedData(name="group_counts"),
        ).to_dict(validate=True)

    late_night_numeric_outcomes()


@app.cell
def _(mo):
    mo.md("""
    ## Segments
    """)


@app.cell
def _(
    BAR_HEIGHT,
    CHART_WIDTH,
    IMPACT_ORDER,
    IMPACT_RANGE,
    PAD,
    alt,
    chart_title,
    filtered_df,
    n_subtitle,
):
    def build_platform_impact(df, *, data=None, title=None):
        source = df if data is None else data
        impact_order = IMPACT_ORDER
        impact_colors = IMPACT_RANGE
        hover = alt.selection_point(on='pointerover', clear='pointerout')
        chart = alt.Chart(source).transform_aggregate(
            Count='count()',
            groupby=["Primary_Platform", "Overall_Impact"]
        ).transform_joinaggregate(
            Total='sum(Count)',
            groupby=["Primary_Platform"]
        ).transform_calculate(
            Percentage='datum.Count / datum.Total'
        ).mark_bar().encode(
            y=alt.Y("Primary_Platform:N", sort=alt.EncodingSortField(field="Total", op="max", order="descending"), title="Platform"),
            x=alt.X("Count:Q", stack="normalize", axis=alt.Axis(format="%"), title="Share"),
            color=alt.Color("Overall_Impact:N", title="Overall Impact", sort=impact_order,
                            scale=alt.Scale(domain=impact_order, range=impact_colors)),
            tooltip=[
                alt.Tooltip("Primary_Platform:N", title="Platform"),
                alt.Tooltip("Overall_Impact:N", title="Overall Impact"),
                alt.Tooltip("Count:Q", title="Count of Records"),
                alt.Tooltip("Percentage:Q", title="Percentage", format=".1%"),
            ],
            opacity=alt.condition(hover, alt.value(1), alt.value(0.75))
        ).properties(
            height=BAR_HEIGHT,
            width=CHART_WIDTH,
            padding=PAD,
            config={'axis': {'grid': True}}
        ).configure(background='transparent').configure_axis(gridOpacity=0.25).add_params(hover)
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def platform_impact():
        return build_platform_impact(
            filtered_df,
            title=chart_title("Overall Impact by Primary Platform", n_subtitle(filtered_df, caveat="Compared by primary platform; observational data, not causal evidence.")),
        )

    def export_platform_impact_spec(df):
        return build_platform_impact(df, data=alt.NamedData(name="chart_rows")).to_dict(validate=True)

    platform_impact()


@app.cell
def _(
    ACADEMIC_ORDER,
    BAR_HEIGHT,
    CHART_WIDTH,
    PAD,
    SMALL_N,
    alt,
    chart_title,
    filtered_df,
    n_subtitle,
):
    def build_academic_and_platform_comp(df, *, data=None, title=None):
        source = df if data is None else data
        selection = alt.selection_point(fields=["Academic_Level"], bind="legend")
        chart = (
            alt.Chart(source)
            .transform_aggregate(
                Cell_Count="count()",
                groupby=["Primary_Platform", "Academic_Level"],
            )
            .transform_calculate(
                Small_Flag=f"datum.Cell_Count < {SMALL_N} ? 'SMALL n (<30)' : ''"
            )
            .mark_bar()
            .encode(
                x=alt.X("Primary_Platform:N", sort=alt.EncodingSortField(field="Cell_Count", op="sum", order="descending"), title="Primary Platform"),
                y=alt.Y("Cell_Count:Q", title="Number of Records"),
                color=alt.Color("Academic_Level:N", sort=ACADEMIC_ORDER, title="Academic Level", scale=alt.Scale(scheme="reds")),
                opacity=alt.condition(selection, alt.value(1), alt.value(0.25)),
                fillOpacity=alt.condition(f"datum.Cell_Count < {SMALL_N}", alt.value(0.45), alt.value(1)),
                tooltip=[
                    alt.Tooltip("Primary_Platform:N", title="Primary Platform"),
                    alt.Tooltip("Academic_Level:N", title="Academic Level"),
                    alt.Tooltip("Cell_Count:Q", title="Cell Count", format=",d"),
                    alt.Tooltip("Small_Flag:N", title="Small-n Status"),
                ],
                xOffset=alt.XOffset("Academic_Level:N", sort=ACADEMIC_ORDER),
            )
            .add_params(selection)
            .properties(width=CHART_WIDTH, height=BAR_HEIGHT, padding=PAD)
            .configure(background="transparent")
            .configure_axis(gridOpacity=0.25)
        )
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def academic_and_platform_comp():
        return build_academic_and_platform_comp(
            filtered_df,
            title=chart_title("Academic Level by Primary Platform", n_subtitle(filtered_df) + ["Cells with n < 30 are marked SMALL n (<30)."]),
        )

    def export_academic_and_platform_comp_spec(df):
        return build_academic_and_platform_comp(df, data=alt.NamedData(name="chart_rows")).to_dict(validate=True)

    academic_and_platform_comp()


@app.cell
def _(
    BAR_HEIGHT,
    CHART_WIDTH,
    COUNT_PANEL_HEIGHT,
    DEVICE_ORDER,
    GENDER_ORDER,
    PAD,
    SMALL_N,
    alt,
    chart_title,
    filtered_df,
    n_subtitle,
    pl,
):
    def summarize_gender_device(df):
        summary_records = []
        for gender_value in GENDER_ORDER:
            for device_value in DEVICE_ORDER:
                values = (
                    df
                    .filter(
                        (pl.col("Gender") == gender_value)
                        & (pl.col("Device_Type") == device_value)
                    )
                    .select("Daily_Usage_Hours")
                    .to_series()
                    .drop_nulls()
                    .drop_nans()
                    .to_list()
                )
                n_group = len(values)
                mean_usage = sum(values) / n_group if n_group else None
                if n_group > 1:
                    variance = sum((value - mean_usage) ** 2 for value in values) / (n_group - 1)
                    margin = 1.96 * (variance / n_group) ** 0.5
                    ci_lower = mean_usage - margin
                    ci_upper = mean_usage + margin
                else:
                    ci_lower = None
                    ci_upper = None
                summary_records.append(
                    {
                        "Gender": gender_value,
                        "Device_Type": device_value,
                        "Mean_Daily_Usage_Hours": mean_usage,
                        "CI_Lower": ci_lower if n_group >= SMALL_N else None,
                        "CI_Upper": ci_upper if n_group >= SMALL_N else None,
                        "Group_N": n_group,
                        "Small_Flag": "SMALL n (<30)" if n_group < SMALL_N else "",
                    }
                )
        return pl.DataFrame(
            summary_records,
            schema={
                "Gender": pl.String,
                "Device_Type": pl.String,
                "Mean_Daily_Usage_Hours": pl.Float64,
                "CI_Lower": pl.Float64,
                "CI_Upper": pl.Float64,
                "Group_N": pl.Int64,
                "Small_Flag": pl.String,
            },
        )

    def build_daily_usage_to_gender_and_device(df, *, summary=None, data=None, title=None):
        summary = summarize_gender_device(df) if summary is None else summary
        source = summary if data is None else data

        selection = alt.selection_point(fields=["Device_Type"])
        count_chart = (
            alt.Chart(source)
            .transform_aggregate(
                Device_Count="sum(Group_N)",
                groupby=["Device_Type"],
            )
            .mark_bar(size=20, cursor="pointer")
            .encode(
                y=alt.Y("Device_Type:N", sort=DEVICE_ORDER, title="Device Type"),
                x=alt.X("Device_Count:Q", title="Number of Records"),
                color=alt.Color(
                    "Device_Type:N",
                    sort=DEVICE_ORDER,
                    title="Device Type",
                    scale=alt.Scale(scheme="reds"),
                    legend=None,
                ),
                opacity=alt.condition(selection, alt.value(1), alt.value(0.25)),
                tooltip=[
                    alt.Tooltip("Device_Type:N", title="Device Type"),
                    alt.Tooltip("Device_Count:Q", title="Number of Records", format=",d"),
                ],
            )
            .add_params(selection)
            .properties(width=CHART_WIDTH, height=COUNT_PANEL_HEIGHT)
        )
        selected_opacity = alt.condition(selection, alt.value(1), alt.value(0.25))
        small_opacity = alt.condition(
            f"datum.Group_N < {SMALL_N}", alt.value(0.45), alt.value(1)
        )

        mean_chart = (
            alt.Chart(source)
            .mark_bar(size=30)
            .encode(
                x=alt.X("Gender:N", sort=GENDER_ORDER, title="Gender", axis=alt.Axis(labelAngle=0)),
                y=alt.Y(
                    "Mean_Daily_Usage_Hours:Q",
                    title="Mean Daily Usage (hours)",
                ),
                color=alt.Color(
                    "Device_Type:N",
                    sort=DEVICE_ORDER,
                    title="Device Type",
                    scale=alt.Scale(scheme="reds"),
                ),
                opacity=selected_opacity,
                fillOpacity=small_opacity,
                tooltip=[
                    alt.Tooltip("Gender:N", title="Gender"),
                    alt.Tooltip("Device_Type:N", title="Device Type"),
                    alt.Tooltip("Mean_Daily_Usage_Hours:Q", title="Mean Daily Usage (hours)", format=",.2f"),
                    alt.Tooltip("Group_N:Q", title="Group n", format=",d"),
                    alt.Tooltip("Small_Flag:N", title="Small-n Status"),
                    alt.Tooltip("CI_Lower:Q", title="95% CI Lower", format=",.2f"),
                    alt.Tooltip("CI_Upper:Q", title="95% CI Upper", format=",.2f"),
                ],
                xOffset=alt.XOffset("Device_Type:N", sort=DEVICE_ORDER),
            )
            .properties(width=CHART_WIDTH, height=BAR_HEIGHT)
        )

        error_bars = (
            alt.Chart(source)
            .transform_filter(f"datum.Group_N >= {SMALL_N}")
            .mark_errorbar(ticks=True, color="#665c5a")
            .encode(
                x=alt.X("Gender:N", sort=GENDER_ORDER, title="Gender", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("CI_Lower:Q", title="Mean Daily Usage (hours)"),
                y2=alt.Y2("CI_Upper:Q"),
                xOffset=alt.XOffset("Device_Type:N", sort=DEVICE_ORDER),
            )
        )

        daily_usage_to_gender_and_device = (
            (alt.layer(mean_chart, error_bars) & count_chart)
            .properties(
                padding=PAD,
                config={"axis": {"grid": True}},
            )
            .configure(background="transparent")
            .configure_axis(gridOpacity=0.25)
        )
        if title is not None:
            daily_usage_to_gender_and_device = daily_usage_to_gender_and_device.properties(title=title)
        return daily_usage_to_gender_and_device

    def daily_usage_to_gender_and_device():
        return build_daily_usage_to_gender_and_device(
            filtered_df,
            title=chart_title(
                "Mean Daily Usage by Gender and Device",
                n_subtitle(
                    filtered_df,
                    caveat=(
                        "Mean with 95% CI; observational data, not causal evidence; "
                        "groups with n < 30 are marked and CI hidden."
                    ),
                ),
            ),
        )

    def export_daily_usage_to_gender_and_device_spec(df):
        summary = summarize_gender_device(df)
        return build_daily_usage_to_gender_and_device(
            df, summary=summary, data=alt.NamedData(name="chart_rows")
        ).to_dict(validate=True)

    daily_usage_to_gender_and_device()


@app.cell
def _(
    BAR_HEIGHT,
    CHART_WIDTH,
    COMPARISON_ORDER,
    PAD,
    alt,
    chart_title,
    filtered_df,
    group_label,
    n_subtitle,
    pl,
    valid_n,
):
    def build_stress_by_comparison(df, *, data=None, lookup_data=None, title=None):
        source = df if data is None else data
        label_records = []
        for comparison_order, comparison_value in enumerate(COMPARISON_ORDER):
            group = df.filter(pl.col("Social_Comparison_Frequency") == comparison_value)
            n_stress = valid_n(group, "Perceived_Stress_Score")
            label_records.append({
                "Social_Comparison_Frequency": comparison_value,
                "Comparison_Order": comparison_order,
                "Comparison_Label": group_label(comparison_value, n_stress),
                "Valid_N": n_stress,
            })
        label_df = pl.DataFrame(label_records, schema={
            "Social_Comparison_Frequency": pl.String,
            "Comparison_Order": pl.Int64,
            "Comparison_Label": pl.String,
            "Valid_N": pl.Int64,
        })
        lookup = label_df if lookup_data is None else lookup_data
        chart = (
            alt.Chart(source)
            .transform_lookup(
                lookup="Social_Comparison_Frequency",
                from_=alt.LookupData(data=lookup, key="Social_Comparison_Frequency", fields=["Comparison_Order", "Comparison_Label", "Valid_N"]),
            )
            .transform_filter("isValid(datum.Perceived_Stress_Score) && !isNaN(datum.Perceived_Stress_Score)")
            .mark_boxplot(size=30)
            .encode(
                y=alt.Y("Comparison_Label:N", sort=alt.EncodingSortField(field="Comparison_Order", order="ascending"), title="Social Comparison"),
                x=alt.X("Perceived_Stress_Score:Q", title="Perceived Stress Score", scale=alt.Scale(zero=False)),
                color=alt.Color("Social_Comparison_Frequency:N", sort=COMPARISON_ORDER, title="Social Comparison", scale=alt.Scale(scheme="reds"), legend=None),
                tooltip=[
                    alt.Tooltip("Comparison_Label:N", title="Social Comparison"),
                    alt.Tooltip("Valid_N:Q", title="Valid n", format=",d"),
                    alt.Tooltip("Perceived_Stress_Score:Q", title="Perceived Stress Score", format=",.1f"),
                ],
            )
            .properties(height=BAR_HEIGHT, width=CHART_WIDTH, padding=PAD, config={"axis": {"grid": True}})
            .configure(background="transparent")
            .configure_axis(gridOpacity=0.25)
        )
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def stress_by_comparison():
        return build_stress_by_comparison(
            filtered_df,
            title=chart_title("Perceived Stress by Social Comparison Frequency", n_subtitle(filtered_df, valid_columns=[("Perceived_Stress_Score", "Perceived Stress Score")], caveat="Compared by social comparison frequency; observational data, not causal evidence.")),
        )

    def export_stress_by_comparison_spec(df):
        return build_stress_by_comparison(df, data=alt.NamedData(name="chart_rows"), lookup_data=alt.NamedData(name="group_counts")).to_dict(validate=True)

    stress_by_comparison()


@app.cell
def _(
    CHART_WIDTH,
    PAD,
    SCATTER_HEIGHT,
    alt,
    chart_title,
    filtered_df,
    n_subtitle,
):
    def build_daily_usage_sleep_quality_relation(df, *, data=None, title=None):
        source = df if data is None else data
        nearest = alt.selection_point(
            nearest=True, 
            on="pointerover", 
            fields=["Sleep_Quality_Score"], 
            empty=False,
            encodings=["x"],
        )
        line = alt.Chart(source).mark_line(color="#f6573f").encode(
            x=alt.X("Sleep_Quality_Score:Q", title="Sleep Quality Score", axis=alt.Axis(format="d")),
            y=alt.Y("Daily_Usage_Hours:Q", title="Mean Daily Usage (hours)", aggregate="mean"),
        )
        when_near = alt.when(nearest)
        points = line.mark_point(color="#fcb49a").encode(
            opacity=when_near.then(alt.value(1)).otherwise(alt.value(0)),
        )
        rules = (
            alt.Chart(source)
            .transform_aggregate(
                Mean_Daily_Usage_Hours="mean(Daily_Usage_Hours)",
                groupby=["Sleep_Quality_Score", "Sleep_Quality_Category"],
            )
            .mark_rule(color="black", opacity=1)
            .encode(
                x=alt.X("Sleep_Quality_Score:Q", title="Sleep Quality Score"),
                opacity=when_near.then(alt.value(0.3)).otherwise(alt.value(0)),
                tooltip=[
                    alt.Tooltip("Sleep_Quality_Score:Q", format=",.0f", title="Sleep Quality Score"),
                    alt.Tooltip("Mean_Daily_Usage_Hours:Q", format=",.2f", title="Mean Daily Usage (hours)"),
                    alt.Tooltip("Sleep_Quality_Category:N", title="Sleep Quality Category", format=""),
                ],
            )
            .add_params(nearest)
        )
        chart = alt.layer(line, points, rules).properties(
            height=SCATTER_HEIGHT, width=CHART_WIDTH, padding=PAD, config={"axis": {"grid": True}}
        ).configure(background="transparent").configure_axis(gridOpacity=0.25)
        if title is not None: chart = chart.properties(title=title)
        return chart

    def daily_usage_sleep_quality_relation():
        return build_daily_usage_sleep_quality_relation(
            filtered_df,
            title=chart_title("Daily Usage and Sleep Quality", n_subtitle(filtered_df, caveat="Observational association; not evidence of causality.")),
        )

    def export_daily_usage_sleep_quality_relation_spec(df):
        return build_daily_usage_sleep_quality_relation(df, data=alt.NamedData(name="chart_rows"), title=None).to_dict(validate=True)

    daily_usage_sleep_quality_relation()


@app.cell
def _(mo):
    mo.md("""
    ## Drill-Down
    """)


@app.cell
def _(CHART_WIDTH, alt, chart_title, filtered_df, mo, n_subtitle):
    def build_weekend_hist(df, *, data=None, title=None):
        source = df if data is None else data
        hover = alt.selection_point(on='pointerover', clear='pointerout')
        chart = alt.Chart(source).mark_bar(color='#f65840').encode(
            x=alt.X("Weekend_Extra_Hours:Q", bin=alt.Bin(step=0.5), title="Weekend Extra Hours"),
            y=alt.Y("count():Q", title="Count of Records"),
            tooltip=[alt.Tooltip("Weekend_Extra_Hours:Q", bin=alt.Bin(step=0.5), title="Weekend Extra Hours"), alt.Tooltip("count():Q", title="Count of Records")],
            opacity=alt.condition(hover, alt.value(1), alt.value(0.75))
        ).properties(
            width=CHART_WIDTH,
            config={'axis': {'grid': True}}
        ).configure(background='transparent').configure_axis(gridOpacity=0.25).add_params(hover)
        if title is not None:
            chart = chart.properties(title=title)
        return chart

    def weekend_hist():
        return build_weekend_hist(
            filtered_df,
            title=chart_title("Weekend Extra Hours Distribution", n_subtitle(filtered_df, caveat="Histogram with 0.5-hour bin width.")),
        )

    def export_weekend_hist_spec(df):
        return build_weekend_hist(df, data=alt.NamedData(name="chart_rows")).to_dict(validate=True)

    mo.accordion({"Drill-down: Weekend Extra Hours": weekend_hist()})


if __name__ == "__main__":
    app.run()
