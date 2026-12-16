"""Read and apply row-level security (RLS) rules, build one data cube per person. Standard library only.

Rule semantics
- A row in the RLS table (email, column, value) allows every raw data row whose
  column <column> equals <value>. Any column of your data works: region, team, store …
- value "*" allows every value of that column (e.g. leadership).
- The table is a CSV: permissions.csv in the work folder (default after install.sh), any other
  local file, an object in the bucket (gs://...), or a Google Sheet (RLS_TABLE=sheet:<id>).
- Several rules for one person are OR-combined (union).
- No rule means no data. There is no "everything if nothing is listed".
"""
import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class RlsError(Exception):
    pass


def load_config() -> dict:
    """config.env in the kit root (written by install.sh). Missing file -> empty dict."""
    cfg = {}
    path = ROOT / "config.env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"')
    return cfg


def rls_source() -> str:
    """RLS_TABLE from config.env: 'gs://…', 'sheet:<id>' or a CSV path (relative to the kit root)."""
    src = load_config().get("RLS_TABLE", "permissions.csv")
    if src.startswith(("sheet:", "gs://")):
        return src
    p = Path(src)
    return str(p if p.is_absolute() else ROOT / p)


def read_rls_rows(source) -> list:
    """All rows of the RLS table as dicts with keys email, column, value."""
    source = str(source)
    if source.startswith("sheet:"):
        import sheets
        values = sheets.read(load_config().get("PROJECT", ""), source[len("sheet:"):])
        if not values:
            return []
        header = [h.strip().lower() for h in values[0]]
        rows = [dict(zip(header, v + [""] * (len(header) - len(v)))) for v in values[1:]]
        fields = header
    elif source.startswith("gs://"):
        import io
        import gcs_table
        r = csv.DictReader(io.StringIO(gcs_table.read(source)))
        fields = [h.strip().lower() for h in (r.fieldnames or [])]
        rows = [{k.strip().lower(): v for k, v in row.items()} for row in r]
    else:
        with open(source, newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            fields = [h.strip().lower() for h in (r.fieldnames or [])]
            rows = [{k.strip().lower(): v for k, v in row.items()} for row in r]
    if not fields:
        raise RlsError(f"RLS table {source} is empty or could not be read.")
    missing = {"email", "column", "value"} - set(fields)
    if missing:
        raise RlsError(f"RLS table is missing columns: {', '.join(sorted(missing))} (expected: email, column, value)")
    return [{k: (row.get(k) or "").strip() for k in ("email", "column", "value")} for row in rows]


def person_key(email: str) -> str:
    """Folder name for people/<person>/: derived from the email, only a-z, 0-9 and '-'."""
    return re.sub(r"[^a-z0-9]+", "-", email.strip().lower()).strip("-")


def load_rls(source) -> dict:
    rules = defaultdict(list)
    for row in read_rls_rows(source):
        if row["email"]:
            rules[row["email"].lower()].append((row["column"], row["value"]))
    return dict(rules)


def load_csv(path) -> list:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_labels(path) -> dict:
    labels = defaultdict(dict)
    if Path(path).exists():
        for row in load_csv(path):
            labels[row["entity_type"]][row["entity_id"]] = row["name"]
    return labels


def check_rules(rules, rls_columns):
    for etype, _ in rules:
        if etype not in rls_columns:
            raise RlsError(f"Column '{etype}' is not an RLS column of this dashboard "
                           f"(allowed: {', '.join(rls_columns)})")


def visible(row, rules) -> bool:
    return any(value == "*" or row.get(etype) == value for etype, value in rules)


def apply_rls(rows, rules):
    return [r for r in rows if visible(r, rules)]


def build_cube(definition, rows, email, rules, labels, rls_on=True):
    """Aggregate the (already filtered) rows to the dashboard's dimensions."""
    dims = [d["name"] for d in definition["dimensions"]]
    measures = definition["measures"]
    sums = defaultdict(lambda: [0.0] * len(measures))
    for r in rows:
        key = tuple(r[d] for d in dims)
        for i, m in enumerate(measures):
            sums[key][i] += float(r[m["name"]])
    cube_rows = [list(k) + [round(v, 2) for v in vals] for k, vals in sorted(sums.items())]
    seen = {t: sorted({r[t] for r in rows}) for t in definition["rls_columns"]}
    # Labels only for visible entities: no names of other stores end up in the file
    cube_labels = {t: {i: labels.get(t, {}).get(i, i) for i in ids} for t, ids in seen.items()}
    return {
        "schema_version": 1,
        "dashboard": definition["dashboard"],
        "title": definition.get("title", definition["dashboard"]),
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "person": {"email": email, "key": person_key(email)},
        "rls": {
            "active": rls_on,
            "rules": [{"column": t, "value": i} for t, i in rules] if rls_on else [],
            "visible_entities": {t: len(v) for t, v in seen.items()},
        },
        "dimensions": definition["dimensions"],
        "measures": measures,
        "labels": cube_labels,
        "columns": dims + [m["name"] for m in measures],
        "rows": cube_rows,
    }


def cube_for_person(definition, email, rls, raw, labels, without_rls=False):
    email = email.strip().lower()
    if without_rls:
        return build_cube(definition, raw, email, [], labels, rls_on=False)
    rules = rls.get(email)
    if not rules:
        raise RlsError(f"{email}: no row in the RLS table. No rule, no cube.")
    check_rules(rules, definition["rls_columns"])
    return build_cube(definition, apply_rls(raw, rules), email, rules, labels)


def load_definition(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def embed(template: str, cube: dict) -> str:
    """Insert the cube as a JSON block before the template's main script: the first line that is exactly
    '<script>'. Matching the whole line keeps comments that mention the tag from being hit. '</' is escaped."""
    data = json.dumps(cube, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    i = template.index("\n<script>\n") + 1
    return template[:i] + f'<script id="cube-data" type="application/json">{data}</script>\n' + template[i:]
