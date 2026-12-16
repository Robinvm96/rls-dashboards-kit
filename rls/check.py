"""Before every share: show who sees which entities.

    python3 rls/check.py --dashboard sales [--person a@example.com ...]

Prints a Markdown table and warnings (no rule, unknown entity, full access via "*").
Exit code 1 if a requested person has no rule.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cube"))
from rlslib import ROOT, apply_rls, load_csv, load_definition, load_labels, load_rls, rls_source  # noqa: E402


def short(ids, n=6):
    ids = sorted(ids)
    return (", ".join(ids[:n]) + (f" … (+{len(ids) - n})" if len(ids) > n else "")) if ids else "–"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--dashboard", required=True)
    p.add_argument("--person", action="append", help="only these people (default: everyone in the RLS table)")
    p.add_argument("--rls", default=None)
    p.add_argument("--entities", default=str(ROOT / "data/entities.csv"))
    a = p.parse_args(argv)

    definition = load_definition(ROOT / f"dashboards/{a.dashboard}.cube.json")
    raw = load_csv(ROOT / definition["source"])
    rls = load_rls(a.rls or rls_source())
    labels = load_labels(a.entities)
    cols = definition["rls_columns"]
    first = definition["measures"][0]["name"]
    total = sum(float(r[first]) for r in raw) or 1
    people = [x.strip().lower() for x in a.person] if a.person else sorted(rls)

    warnings, without = [], 0
    print(f"## RLS check: dashboard '{a.dashboard}', {len(people)} person(s)\n")
    print("| Person | Rules | " + " | ".join(f"visible {c}" for c in cols) + f" | Rows | Share of {first} |")
    print("|---|---|" + "---|" * len(cols) + "---|---|")
    for email in people:
        rules = rls.get(email, [])
        if not rules:
            without += 1
            warnings.append(f"{email}: no rule, gets NO page.")
            print(f"| {email} | – | " + " | ".join("–" for _ in cols) + " | 0 | 0 % |")
            continue
        for etype, value in rules:
            if etype not in cols:
                warnings.append(f"{email}: column '{etype}' is not an RLS column of this dashboard.")
            elif value == "*":
                warnings.append(f"{email}: full access to every '{etype}'.")
            elif value not in {r[etype] for r in raw}:
                warnings.append(f"{email}: {etype} '{value}' does not occur in the data (typo?).")
        rows = apply_rls(raw, rules)
        share = 100 * sum(float(r[first]) for r in rows) / total
        print(f"| {email} | " + "; ".join(f"{t}={i}" for t, i in rules) + " | "
              + " | ".join(short({r[c] for r in rows}) for c in cols) + f" | {len(rows)} | {share:.1f} % |")
    if warnings:
        print("\n**Warnings**\n")
        for w in warnings:
            print(f"- {w}")
    return 1 if without else 0


if __name__ == "__main__":
    sys.exit(main())
