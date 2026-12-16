"""Add a permission to the RLS table, e.g. "region1.lead@example.com may see Region 1".

    python3 rls/add.py --dashboard sales --person x@example.com --value "Region 1"     # finds the column
    python3 rls/add.py --dashboard sales --person x@example.com --column region --value Region 1
    ... add --apply to really write it (default: show what would be written)

The column must be an RLS column of the dashboard and the value must occur in the data
(case-insensitive; the spelling from the data is stored). "*" means every value of the column.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cube"))
from rlslib import ROOT, load_config, load_csv, load_definition, load_labels, read_rls_rows, rls_source  # noqa: E402


def find(raw, labels, columns, value):
    """All (column, stored value) pairs whose data value or label matches value, case-insensitive."""
    v = value.strip().lower()
    hits = set()
    for col in columns:
        for data_value in {r[col] for r in raw}:
            name = labels.get(col, {}).get(data_value, "")
            if v in (data_value.lower(), name.lower()):
                hits.add((col, data_value))
    return sorted(hits)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--dashboard", required=True)
    p.add_argument("--person", required=True)
    p.add_argument("--value", required=True, help='e.g. Region 1, "Region 1", S03, or * for all')
    p.add_argument("--column", help="e.g. region, team, store (optional: searched in the data)")
    p.add_argument("--rls", default=None)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args(argv)

    definition = load_definition(ROOT / f"dashboards/{a.dashboard}.cube.json")
    raw = load_csv(ROOT / definition["source"])
    labels = load_labels(ROOT / "data/entities.csv")
    columns = definition["rls_columns"]
    email = a.person.strip().lower()

    if a.column and a.column not in columns:
        sys.exit(f"'{a.column}' is not an RLS column of '{a.dashboard}'. Possible: {', '.join(columns)}")
    if a.value.strip() == "*":
        if not a.column:
            sys.exit("For * (everything) name the column, e.g. --column region.")
        hits = [(a.column, "*")]
    else:
        hits = find(raw, labels, [a.column] if a.column else columns, a.value)
    if not hits:
        sys.exit(f"'{a.value}' does not occur in {', '.join([a.column] if a.column else columns)}. Check the spelling.")
    if len(hits) > 1:
        sys.exit("Ambiguous, found in: " + ", ".join(f"{c}={v}" for c, v in hits) + ". Add --column.")
    column, value = hits[0]

    source = a.rls or rls_source()
    existing = {(r["email"].lower(), r["column"], r["value"]) for r in read_rls_rows(source)}
    if (email, column, value) in existing:
        print(f"Already in the RLS table: {email} | {column} | {value}")
        return 0
    print(f"{'Adding' if a.apply else 'Would add'}: {email} | {column} | {value}   ->  {source}")
    if not a.apply:
        print("Dry run. Add --apply to write it.")
        return 0
    if source.startswith("gs://"):
        import gcs_table
        gcs_table.append(source, [[email, column, value]])
    elif source.startswith("sheet:"):
        import sheets
        sheets.append(load_config().get("PROJECT", ""), source[len("sheet:"):], [[email, column, value]])
    else:
        with open(source, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([email, column, value])
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
