"""Tests for RLS filtering and the per-person pages.

    python3 -m unittest discover -s tests -v
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cube"))
from rlslib import RlsError, cube_for_person, embed, load_csv, load_definition, load_labels, load_rls  # noqa: E402

DEF = load_definition(ROOT / "dashboards/sales.cube.json")
RAW = load_csv(ROOT / "data/raw_data.csv")
RLS = load_rls(ROOT / "rls/example_permissions.csv")
LAB = load_labels(ROOT / "data/entities.csv")


def cube(email, **kw):
    return cube_for_person(DEF, email, RLS, RAW, LAB, **kw)


def total(c, col="revenue"):
    i = c["columns"].index(col)
    return sum(r[i] for r in c["rows"])


def values(c, col):
    i = c["columns"].index(col)
    return {r[i] for r in c["rows"]}


class RlsTest(unittest.TestCase):
    def test_ceo_sees_everything(self):
        self.assertAlmostEqual(total(cube("ceo.example@example.com")), sum(float(r["revenue"]) for r in RAW), 0)

    def test_region1_lead_sees_only_region_1(self):
        c = cube("region1.lead@example.com")
        self.assertEqual(values(c, "region"), {"Region 1"})
        self.assertEqual(set(c["labels"]["store"]), {"S01", "S02", "S03"})

    def test_store_plus_customer_is_union(self):
        c = cube("store.manager@example.com")
        expected = sum(float(r["revenue"]) for r in RAW if r["store"] == "S03" or r["customer"] == "C017")
        self.assertAlmostEqual(total(c), expected, 0)
        self.assertEqual(values(c, "store"), {"S03", "S06"})

    def test_no_foreign_names_in_page(self):
        text = json.dumps(cube("region1.lead@example.com"))
        for other in ["Region 2", "Alpine Store", "River Store"]:
            self.assertNotIn(other, text)

    def test_no_rule_no_cube(self):
        with self.assertRaises(RlsError):
            cube("unknown@example.com")

    def test_without_rls_is_marked(self):
        c = cube("region1.lead@example.com", without_rls=True)
        self.assertFalse(c["rls"]["active"])
        self.assertEqual(len(values(c, "region")), 4)

    def test_three_people_three_totals(self):
        self.assertEqual(len({round(total(cube(e))) for e in RLS}), 3)

    def test_embed_escapes_script_end(self):
        page = embed("<html><!-- before the first <script> -->\n<script>\nx\n</script></html>", {"title": "</script><b>"})
        self.assertLess(page.index("cube-data"), page.index("\n<script>\n"))
        self.assertGreater(page.index("cube-data"), page.index("-->"))
        block = re.search(r'<script id="cube-data"[^>]*>(.*?)</script>', page).group(1)
        self.assertEqual(json.loads(block)["title"], "</script><b>")


class AddTest(unittest.TestCase):
    def run_add(self, *args):
        with tempfile.TemporaryDirectory() as d:
            table = Path(d) / "rls.csv"
            table.write_text("email,column,value\n", encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "rls/add.py"), "--dashboard", "sales",
                                "--rls", str(table), *args], capture_output=True, text=True)
            return r, table.read_text(encoding="utf-8")

    def test_finds_column_from_label(self):
        r, table = self.run_add("--person", "A@example.com", "--value", "Region 1", "--apply")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("a@example.com,region,Region 1", table)

    def test_dry_run_writes_nothing(self):
        r, table = self.run_add("--person", "a@example.com", "--value", "Region 1")
        self.assertEqual(table.strip(), "email,column,value")

    def test_unknown_value_refused(self):
        r, _ = self.run_add("--person", "a@example.com", "--value", "Mars", "--apply")
        self.assertNotEqual(r.returncode, 0)

    def test_column_must_be_rls_column(self):
        r, _ = self.run_add("--person", "a@example.com", "--column", "quantity", "--value", "5", "--apply")
        self.assertNotEqual(r.returncode, 0)


FAKE_GCLOUD = """#!/usr/bin/env python3
import os, shutil, sys
store = os.environ["FAKE_GCS"]
a = sys.argv[1:]
path = lambda url: os.path.join(store, url.replace("gs://", "").replace("/", "_"))
gen = lambda url: str(os.stat(path(url)).st_mtime_ns)
if a[:2] == ["storage", "cat"]:
    sys.stdout.write(open(path(a[2])).read())
elif a[:3] == ["storage", "objects", "describe"]:
    print(gen(a[3]))
elif a[:2] == ["storage", "cp"]:
    want = [x.split("=", 1)[1] for x in a if x.startswith("--if-generation-match=")]
    if want and want[0] != gen(a[3]):
        sys.exit("PreconditionFailed")
    shutil.copy(a[2], path(a[3]))
"""


class BucketTableTest(unittest.TestCase):
    """RLS table as CSV object in the bucket, with a fake gcloud that stores objects in a temp dir."""

    def test_add_and_read_from_bucket(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            bin_dir, store = Path(d) / "bin", Path(d) / "store"
            bin_dir.mkdir(); store.mkdir()
            (bin_dir / "gcloud").write_text(FAKE_GCLOUD); (bin_dir / "gcloud").chmod(0o755)
            (store / "b_rls_rls.csv").write_text("email,column,value\nregion1.lead@example.com,region,Region 1\n")
            env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "FAKE_GCS": str(store)}
            r = subprocess.run([sys.executable, str(ROOT / "rls/add.py"), "--dashboard", "sales", "--rls", "gs://b/rls/rls.csv",
                                "--person", "anna@example.com", "--value", "Region 2", "--apply"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertIn("anna@example.com,region,Region 2", (store / "b_rls_rls.csv").read_text())
            r = subprocess.run([sys.executable, str(ROOT / "rls/check.py"), "--dashboard", "sales", "--rls", "gs://b/rls/rls.csv"],
                               capture_output=True, text=True, env=env)
            self.assertIn("anna@example.com | region=Region 2", r.stdout)


    def test_edit_uploads_changed_table(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            bin_dir, store = Path(d) / "bin", Path(d) / "store"
            bin_dir.mkdir(); store.mkdir()
            (bin_dir / "gcloud").write_text(FAKE_GCLOUD); (bin_dir / "gcloud").chmod(0o755)
            (store / "b_rls_rls.csv").write_text("email,column,value\nregion1.lead@example.com,region,Region 1\n")
            editor = Path(d) / "ed.sh"
            editor.write_text('#!/bin/sh\necho "anna@example.com,region,Region 2" >> "$1"\n'); editor.chmod(0o755)
            env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "FAKE_GCS": str(store), "EDITOR": str(editor)}
            r = subprocess.run([sys.executable, str(ROOT / "rls/edit.py"), "--rls", "gs://b/rls/rls.csv"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertIn("Saved 2 rule(s)", r.stdout)
            self.assertIn("anna@example.com,region,Region 2", (store / "b_rls_rls.csv").read_text())

class BuildTest(unittest.TestCase):
    def test_build_writes_one_page_per_person(self):
        with tempfile.TemporaryDirectory() as out:
            r = subprocess.run([sys.executable, str(ROOT / "cube/build.py"), "--dashboard", "sales",
                                "--rls", str(ROOT / "rls/example_permissions.csv"), "--out", out,
                                "--person", "region1.lead@example.com", "--person", "nobody@example.com"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)  # nobody has no rule
            self.assertIn("SKIPPED", r.stderr)
            pages = list(Path(out).glob("people/*/sales.html"))
            self.assertEqual([p.parent.name for p in pages], ["region1-lead-example-com"])
            self.assertIn('id="cube-data"', pages[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
