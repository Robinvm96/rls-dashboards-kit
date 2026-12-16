"""Build one page per person: the shared dashboard template with that person's RLS-filtered cube inside.

    python3 cube/build.py --dashboard sales --person region1.lead@example.com [--person ...]

Output (mirrors the bucket layout):
    build/people/<person>/sales.html     open it locally to preview, upload it to share

--without-rls switches filtering off. Only for a share where the user explicitly said so;
the script asks again.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rlslib import (ROOT, RlsError, cube_for_person, embed, load_csv, load_definition,  # noqa: E402
                    load_labels, load_rls, person_key, rls_source)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--dashboard", required=True, help="name, e.g. sales (dashboards/<name>.cube.json + .html)")
    p.add_argument("--person", action="append", required=True, help="email, repeatable")
    p.add_argument("--rls", default=None, help="RLS table: CSV path or sheet:<id> (default: RLS_TABLE in config.env)")
    p.add_argument("--entities", default=str(ROOT / "data/entities.csv"))
    p.add_argument("--out", default=str(ROOT / "build"))
    p.add_argument("--without-rls", action="store_true")
    p.add_argument("--yes", action="store_true", help="skip the confirmation for --without-rls")
    a = p.parse_args(argv)

    definition = load_definition(ROOT / f"dashboards/{a.dashboard}.cube.json")
    template = (ROOT / f"dashboards/{a.dashboard}.html").read_text(encoding="utf-8")
    if a.without_rls and not a.yes:
        if input(f"Switch RLS OFF for '{a.dashboard}'? All {len(a.person)} people see ALL data. "
                 "Type 'without rls' to confirm: ").strip().lower() != "without rls":
            sys.exit("Cancelled, RLS stays on.")

    rls = load_rls(a.rls or rls_source())
    raw = load_csv(ROOT / definition["source"])
    labels = load_labels(a.entities)
    failed = 0
    for email in a.person:
        try:
            cube = cube_for_person(definition, email, rls, raw, labels, without_rls=a.without_rls)
        except RlsError as e:
            print(f"SKIPPED  {e}", file=sys.stderr)
            failed += 1
            continue
        page = Path(a.out) / "people" / person_key(email) / f"{a.dashboard}.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(embed(template, cube), encoding="utf-8")
        print(f"OK  {page.relative_to(a.out)}  ({len(cube['rows'])} cube rows, RLS {'on' if cube['rls']['active'] else 'OFF'})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
