from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

import vl_convert as vl

HERE = Path(__file__).resolve().parent
MANIFEST_PATH = HERE / "manifest.json"
USAGE_ORDER = ["<3 hours", "3-<5 hours", "5-<7 hours", "7-<10 hours", "10+ hours"]
LATE_NIGHT_ORDER = ["No", "Yes"]
COMPARISON_ORDER = ["Never", "Rarely", "Sometimes", "Frequently", "Always"]
ACADEMIC_ORDER = ["High School", "Undergraduate", "Postgraduate"]
GENDER_ORDER = ["Female", "Male", "Non-Binary", "Prefer not to say"]
DEVICE_ORDER = ["Smartphone", "Tablet", "Laptop/PC"]
OUTCOME_ORDER = [
    ("Sleep_Duration_Hours", "Sleep Duration (hours)"),
    ("Mental_Health_Index", "Mental Health Index"),
    ("Perceived_Stress_Score", "Perceived Stress Score"),
    ("Academic_Performance_GPA", "Academic Performance (GPA)"),
]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def datum_fields(expression: str) -> set[str]:
    fields: set[str] = set()
    for match in re.finditer(r"datum(?:\[\s*['\"]([^'\"]+)['\"]\s*\]|\.([A-Za-z_][A-Za-z0-9_]*))", expression):
        fields.add(match.group(1) or match.group(2))
    return fields


def aggregate_alias(item: dict) -> str:
    if item.get("as"):
        return item["as"]
    op = item.get("op", "count")
    field = item.get("field")
    if op == "count" and not field:
        return "count"
    return f"{op}_{field}"


def validate_expression(expression: str, fields: set[str], where: str, errors: list[str]):
    if not isinstance(expression, str):
        return
    for field in sorted(datum_fields(expression)):
        if field not in fields:
            errors.append(f"{where}: expression refers to unavailable field {field!r}")


def apply_transforms(transforms, fields: set[str], externals: dict[str, set[str]], errors: list[str], where: str) -> set[str]:
    current = set(fields)
    for index, transform in enumerate(transforms or []):
        twhere = f"{where}.transform[{index}]"
        if "aggregate" in transform:
            groupby = transform.get("groupby", [])
            for field in groupby:
                if field not in current:
                    errors.append(f"{twhere}: aggregate groupby refers to unavailable field {field!r}")
            for item in transform.get("aggregate", []):
                field = item.get("field")
                if field and field not in current:
                    errors.append(f"{twhere}: aggregate field refers to unavailable field {field!r}")
            output = set(groupby)
            output.update(aggregate_alias(item) for item in transform.get("aggregate", []))
            current = output
        elif "joinaggregate" in transform:
            for field in transform.get("groupby", []):
                if field not in current:
                    errors.append(f"{twhere}: joinaggregate groupby refers to unavailable field {field!r}")
            for item in transform.get("joinaggregate", []):
                field = item.get("field")
                if field and field not in current:
                    errors.append(f"{twhere}: joinaggregate field refers to unavailable field {field!r}")
            current.update(item.get("as") or aggregate_alias(item) for item in transform.get("joinaggregate", []))
        elif "window" in transform:
            for field in transform.get("groupby", []):
                if field not in current:
                    errors.append(f"{twhere}: window groupby refers to unavailable field {field!r}")
            for item in transform.get("window", []):
                field = item.get("field")
                if field and field not in current:
                    errors.append(f"{twhere}: window field refers to unavailable field {field!r}")
                current.add(item.get("as") or aggregate_alias(item))
            for sort in transform.get("sort", []):
                field = sort.get("field")
                if field and field not in current:
                    errors.append(f"{twhere}: window sort refers to unavailable field {field!r}")
        elif "fold" in transform:
            folded = transform.get("fold", [])
            for field in folded:
                if field not in current:
                    errors.append(f"{twhere}: fold refers to unavailable field {field!r}")
            as_fields = transform.get("as", ["key", "value"])
            current.update(as_fields if isinstance(as_fields, list) else [as_fields])
        elif "calculate" in transform:
            validate_expression(transform["calculate"], current, twhere, errors)
            if transform.get("as"):
                current.add(transform["as"])
        elif "lookup" in transform:
            lookup_field = transform.get("lookup")
            if lookup_field and lookup_field not in current:
                errors.append(f"{twhere}: lookup refers to unavailable field {lookup_field!r}")
            source = transform.get("from", {})
            source_data = source.get("data", {}) if isinstance(source, dict) else {}
            source_name = source_data.get("name") if isinstance(source_data, dict) else None
            if not source_name or source_name not in externals:
                errors.append(f"{twhere}: named lookup dataset {source_name!r} is not available")
                source_fields: set[str] = set()
            else:
                source_fields = externals[source_name]
            source_key = source.get("key") if isinstance(source, dict) else None
            if source_key and source_key not in source_fields:
                errors.append(f"{twhere}: lookup key {source_key!r} is not in dataset {source_name!r}")
            requested = source.get("fields", []) if isinstance(source, dict) else []
            for field in requested:
                if field not in source_fields:
                    errors.append(f"{twhere}: lookup output field {field!r} is not in dataset {source_name!r}")
            current.update(requested or source_fields)
        elif "filter" in transform:
            expression = transform["filter"]
            if isinstance(expression, str):
                validate_expression(expression, current, twhere, errors)
        elif "loess" in transform:
            for key in ("loess", "on"):
                field = transform.get(key)
                if field and field not in current:
                    errors.append(f"{twhere}: loess {key} refers to unavailable field {field!r}")
        elif "bin" in transform:
            field = transform.get("field")
            if field and field not in current:
                errors.append(f"{twhere}: bin refers to unavailable field {field!r}")
        else:
            # Unknown transforms are reported rather than silently accepted.
            errors.append(f"{twhere}: unsupported transform keys {sorted(transform)}")
    return current


def encoding_items(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def validate_encoding(encoding: dict, fields: set[str], errors: list[str], where: str, allow_implicit_aggregate: bool = True):
    # First validate source fields used by aggregate encodings against the
    # table before implicit aggregation.
    for channel, value in encoding.items():
        for item in encoding_items(value):
            if not isinstance(item, dict):
                continue
            field = item.get("field")
            if field and field not in fields:
                errors.append(f"{where}.{channel}: refers to unavailable field {field!r}")
            condition = item.get("condition")
            if isinstance(condition, dict):
                if condition.get("field") and condition["field"] not in fields:
                    errors.append(f"{where}.{channel}.condition: refers to unavailable field {condition['field']!r}")
            elif isinstance(condition, list):
                for cond in condition:
                    if isinstance(cond, dict) and cond.get("field") and cond["field"] not in fields:
                        errors.append(f"{where}.{channel}.condition: refers to unavailable field {cond['field']!r}")

    has_aggregate = False
    implicit_groupby: set[str] = set()
    aggregate_outputs: set[str] = set()
    # Positional/mark encodings, not tooltip, are the grouping keys for the
    # conservative implicit-aggregate check. This is the failure mode that
    # catches a raw tooltip field disappearing after aggregation.
    grouping_channels = {"x", "y", "color", "opacity", "size", "shape", "stroke", "strokeDash", "detail", "order", "row", "column", "facet"}
    for channel, value in encoding.items():
        for item in encoding_items(value):
            if not isinstance(item, dict):
                continue
            if item.get("aggregate"):
                has_aggregate = True
                aggregate_outputs.add(aggregate_alias(item))
            elif channel in grouping_channels and item.get("field"):
                implicit_groupby.add(item["field"])

    post_fields = set(fields)
    if has_aggregate and allow_implicit_aggregate:
        # An implicit encoding aggregate replaces the unit table with its
        # grouping keys and aggregate outputs. Explicit transform outputs
        # are retained only when they are themselves part of the unit's
        # already-aggregated table; raw fields not grouped are unavailable.
        post_fields = implicit_groupby | aggregate_outputs
        if not any(item.get("aggregate") for value in encoding.values() for item in encoding_items(value) if isinstance(item, dict) and item.get("field") in fields):
            post_fields = set(fields)

    def check_item(item: dict, channel: str, index: int):
        if not isinstance(item, dict):
            return
        field = item.get("field")
        if field:
            if not item.get("aggregate") and field not in post_fields:
                errors.append(f"{where}.{channel}[{index}]: field {field!r} is unavailable at encoding stage")
        sort = item.get("sort")
        if isinstance(sort, dict) and sort.get("field") and sort["field"] not in post_fields:
            errors.append(f"{where}.{channel}[{index}].sort: field {sort['field']!r} is unavailable")
        condition = item.get("condition")
        conditions = condition if isinstance(condition, list) else [condition]
        for cond in conditions:
            if isinstance(cond, dict) and cond.get("field") and cond["field"] not in post_fields:
                errors.append(f"{where}.{channel}[{index}].condition: field {cond['field']!r} is unavailable")

    for channel, value in encoding.items():
        for index, item in enumerate(encoding_items(value)):
            check_item(item, channel, index)
    return post_fields


def validate_unit(spec: dict, base_fields: set[str], externals: dict[str, set[str]], errors: list[str], where: str):
    fields = apply_transforms(spec.get("transform", []), base_fields, externals, errors, where)
    encoding = spec.get("encoding", {})
    if encoding:
        fields = validate_encoding(encoding, fields, errors, where + ".encoding", allow_implicit_aggregate=not bool(spec.get("transform")))
    return fields


def validate_spec(spec: dict, base_fields: set[str], externals: dict[str, set[str]], errors: list[str], where: str):
    if "layer" in spec:
        top_fields = apply_transforms(spec.get("transform", []), base_fields, externals, errors, where)
        for index, child in enumerate(spec["layer"]):
            validate_spec(child, top_fields, externals, errors, f"{where}.layer[{index}]")
    elif "vconcat" in spec:
        top_fields = apply_transforms(spec.get("transform", []), base_fields, externals, errors, where)
        for index, child in enumerate(spec["vconcat"]):
            validate_spec(child, top_fields, externals, errors, f"{where}.vconcat[{index}]")
    elif "hconcat" in spec:
        top_fields = apply_transforms(spec.get("transform", []), base_fields, externals, errors, where)
        for index, child in enumerate(spec["hconcat"]):
            validate_spec(child, top_fields, externals, errors, f"{where}.hconcat[{index}]")
    elif "concat" in spec:
        top_fields = apply_transforms(spec.get("transform", []), base_fields, externals, errors, where)
        for index, child in enumerate(spec["concat"]):
            validate_spec(child, top_fields, externals, errors, f"{where}.concat[{index}]")
    else:
        validate_unit(spec, base_fields, externals, errors, where)


def axis_label_sequences(svg: str, axis_title: str) -> list[str]:
    sequences = []
    pattern = re.compile(r"aria-label=\"([^\"]*?axis[^\"]*?titled '[^']*?" + re.escape(axis_title) + r"[^\"]*?)\"", re.I)
    for match in pattern.finditer(svg):
        sequences.append(html.unescape(match.group(1)))
    return sequences


def ordered_in_text(text: str, labels: list[str]) -> bool:
    position = -1
    for label in labels:
        index = text.find(label, position + 1)
        if index < 0:
            return False
        position = index
    return True


def group_counts(meta: dict, key: str):
    rows = meta.get("datasets", {}).get("group_counts", [])
    return rows


def order_expectations(name: str, data: dict, meta: dict):
    rows = data.get("rows", [])
    if name == "daily_usage_to_gender_and_device":
        return [("Gender", GENDER_ORDER), ("Device Type", DEVICE_ORDER)]
    if name == "impact_by_usage":
        # Labels are raw category values in this chart.
        return [("Daily Usage Category", USAGE_ORDER)]
    if name == "late_night_impact":
        return [("Late-Night Usage", LATE_NIGHT_ORDER)]
    if name == "stress_by_comparison":
        labels = []
        for category in COMPARISON_ORDER:
            found = next((r for r in group_counts(meta, "group_counts") if r.get("Social_Comparison_Frequency") == category), None)
            labels.append(found.get("Comparison_Label", category) if found else category)
        return [("Social Comparison", labels)]
    if name == "late_night_numeric_outcomes":
        result = [("__row__", [label for _column, label in OUTCOME_ORDER])]
        for _, outcome in OUTCOME_ORDER:
            labels = [r["Group_Label"] for r in group_counts(meta, "group_counts") if r.get("Lookup_Key", "").startswith(outcome + "|")]
            labels = sorted(labels, key=lambda x: 0 if x.startswith("No ") else 1)
            result.append(("Late-Night Usage", labels))
        return result
    if name == "outcome_distributions_by_usage":
        result = [("__row__", [label for _column, label in OUTCOME_ORDER])]
        lookup = {r.get("Lookup_Key"): r.get("Group_Label") for r in group_counts(meta, "group_counts")}
        for _, outcome in OUTCOME_ORDER:
            labels = [lookup.get(f"{outcome}|{usage}", usage) for usage in USAGE_ORDER]
            result.append(("Daily Usage Category", labels))
        return result
    if name in ("platform_impact", "academic_and_platform_comp"):
        col = "Primary_Platform"
        totals = {}
        for row in rows:
            value = row.get(col)
            if value is not None:
                totals[value] = totals.get(value, 0) + 1
        platforms = [x for x, _ in sorted(totals.items(), key=lambda pair: (-pair[1], str(pair[0])))]
        return [("Platform", platforms)] if name == "platform_impact" else [("Primary Platform", platforms)]
    return []


def run_order_check(name: str, spec: dict, data: dict, meta: dict, condition: str) -> list[str]:
    expected = order_expectations(name, data, meta)
    if not expected:
        return []
    runtime = json.loads(json.dumps(spec))
    runtime["data"] = {"values": data.get("rows", [])}
    datasets = meta.get("datasets", {})
    if datasets:
        runtime["datasets"] = datasets
    try:
        svg = vl.vegalite_to_svg(runtime, vl_version="6.4")
    except Exception as exc:
        return [f"order render failed for {name}/{condition}: {exc}"]
    errors = []
    for axis_title, labels in expected:
        if axis_title == "__row__":
            matched = ordered_in_text(svg, labels)
            if not matched:
                errors.append(f"wrong row-facet order for {name}/{condition}; expected {labels!r}")
            continue
        sequences = axis_label_sequences(svg, axis_title)
        if not sequences:
            errors.append(f"order axis {axis_title!r} not found for {name}/{condition}")
            continue
        matched = any(ordered_in_text(sequence, labels) for sequence in sequences)
        if not matched:
            errors.append(f"wrong order for {name}/{condition} axis {axis_title!r}; expected {labels!r}")
    return errors


def parse_overrides(values):
    result = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"override harus chart=path: {value}")
        chart, path = value.split("=", 1)
        result[chart] = Path(path)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Static field-flow and axis-order check for exported Vega-Lite specs")
    parser.add_argument("--override", action="append", default=[], help="override spec path: chart=path")
    args = parser.parse_args()
    manifest = load_json(MANIFEST_PATH)
    overrides = parse_overrides(args.override)
    errors: list[str] = []
    passed = 0
    checked = 0
    for chart in manifest["charts"]:
        name = chart["name"]
        base_fields = set(chart.get("data_columns", []))
        for condition in manifest["conditions"]:
            checked += 1
            spec_path = HERE / chart["spec_files"][condition]
            if name in overrides:
                spec_path = overrides[name]
            data = load_json(HERE / chart["data_files"][condition])
            meta = load_json(HERE / chart["meta_files"][condition])
            external = {}
            for dataset, rows in meta.get("datasets", {}).items():
                if rows:
                    external[dataset] = set(rows[0])
                else:
                    external[dataset] = set()
            spec = load_json(spec_path)
            local_errors: list[str] = []
            validate_spec(spec, base_fields, external, local_errors, name)
            if name not in overrides:
                local_errors.extend(run_order_check(name, spec, data, meta, condition))
            if local_errors:
                errors.extend(f"{name}/{condition}: {error}" for error in local_errors)
                print(f"FAIL {name}/{condition} ({len(local_errors)} issue(s))")
            else:
                passed += 1
                print(f"OK   {name}/{condition}: fields available; order checked")
    print(f"SUMMARY: {passed}/{checked} chart-condition checks passed; {len(errors)} issue(s)")
    if errors:
        print("DETAILS:")
        for error in errors:
            print("- " + error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
