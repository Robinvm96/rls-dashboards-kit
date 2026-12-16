---
name: create-dashboard
description: Turn a data question in chat into an HTML dashboard that works only against the cube schema. Use for "build me a dashboard of ...", "new dashboard", "show X by Y as a dashboard".
---

# Create a dashboard

The result is always two files in the kit's `dashboards/` folder:

- `dashboards/<name>.cube.json`: which dimensions and measures the cube contains, from which source, and which columns RLS filters on.
- `dashboards/<name>.html`: ONE template for everyone. It only knows the cube schema, never the raw data.

## Rule that always applies

Row-level security ALWAYS applies. Every person's page contains only their own, already filtered cube. Never build a template that contains or loads raw data, other people's cubes, or a list of all people or entities. Switching RLS off for a share is the share-dashboard skill's business, never this one's.

## Find the kit

Work in the user's **work folder**: the folder with `CLAUDE.md` and `config.env` (made by `install.sh`, usually `~/rls-dashboards`). If the current folder is not it, read its path from `~/.config/rls-dashboards/kit_path`. If neither exists, suggest running `bash install.sh` from the starter kit once. Run every command below from the work folder. The permission table is `permissions.csv` there (`RLS_TABLE` in `config.env`); `gcs/share.py` copies it to the bucket (`RLS_REMOTE`) on every real share. Use `python3`, or `python` on Windows.

## Steps

1. **Clarify the question.** Which measure, by which dimensions, which period, for whom? At most one follow-up question; otherwise make a sensible assumption and say so.
2. **Check the source.** Read the header of the source CSV. Every column used in the RLS table (values of its `column` field) must exist in the source, otherwise filtering is impossible: stop and say which column is missing.
3. **Write the cube definition** (`dashboards/<name>.cube.json`), shaped like `dashboards/sales.cube.json`:
   - `dimensions`: only what the dashboard shows or filters by. Every dimension multiplies the row count.
   - `measures`: only additive values (`sum`). Rates (margin %) are computed in the page from sums; never store averages of averages. Distinct counts cannot be summed after aggregation: make them a dimension or leave them out.
   - `rls_columns`: every column RLS may filter on, e.g. region, team, store (all values of the RLS table's `column` field that apply to this data). RLS is applied BEFORE aggregation, so an RLS column (e.g. `customer`) may be missing from the cube's dimensions.
4. **Write the template** (`dashboards/<name>.html`), based on `dashboards/sales.html`:
   - Read the cube from `<script id="cube-data" type="application/json">`. `cube/build.py` inserts it before the first plain `<script>`, so keep exactly one `<script>` without attributes.
   - Do not load data from URLs or query strings: Google's signed-in link redirects to a random googleusercontent.com address and drops `?…` and `#…`.
   - Check `schema_version` and required columns; show a clear message instead of empty charts.
   - Header shows `cube.person.email` and the rules from `cube.rls.rules` (`column`, `value`); if `cube.rls.active` is false, show a visible notice.
   - Fill filter lists only from values in the cube; labels from `cube.labels`.
   - Everything inline: no external scripts, fonts or CDNs.
   - Follow a data-visualization skill for charts if one is available.
5. **Test before reporting done:**
   ```bash
   python3 cube/build.py --dashboard <name> --person <person A> --person <person B>
   ```
   Open both files from `build/people/` and take a look (or a screenshot). Same template, different numbers is the acceptance test.
6. **Report** file paths, what the dashboard shows and the assumptions you made. Sharing is done by share-dashboard.
