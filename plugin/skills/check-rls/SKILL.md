---
name: check-rls
description: Show who sees which rows (by region, team, store, ...) before a dashboard is shared. Use for "who sees what", "check RLS", "show permissions", and always before share-dashboard.
---

# Check RLS

Shows, for one dashboard and a list of people, which values each person sees and how much of the data that is. Changes nothing.

## Rule that always applies

Row-level security (RLS) ALWAYS applies. This check runs before EVERY share, even if the user did not ask for it. Anyone without a rule in the RLS table gets no page; there is no "everything if nothing is listed".

## Find the kit

Work in the user's **work folder**: the folder with `CLAUDE.md` and `config.env` (made by `install.sh`, usually `~/rls-dashboards`). If the current folder is not it, read its path from `~/.config/rls-dashboards/kit_path`. If neither exists, suggest running `bash install.sh` from the starter kit once. Run every command below from the work folder. The permission table is `permissions.csv` there (`RLS_TABLE` in `config.env`); `gcs/share.py` copies it to the bucket (`RLS_REMOTE`) on every real share. Use `python3`, or `python` on Windows.

## Steps

1. Take the dashboard name and the people from the request. No people given: everyone in the RLS table.
2. Run:
   ```bash
   python3 rls/check.py --dashboard <name> --person a@example.com --person b@example.com
   ```
3. Show the Markdown table (rules, visible regions/stores/customers, rows, share of the first measure) and explain the warnings in plain words:
   - **no rule**: the person is skipped. Ask whether to add a row to the RLS table, and which one.
   - **full access (`*`)**: name it explicitly so it is not an accident.
   - **value does not occur in the data**: probably a typo; the person would see less than intended. Fix it with the user.
   - **crossing rules** (for example a store plus one customer of another store): the person sees that other store in the dashboard, but only with that one customer's numbers. Point this out, because the figure looks like the store's total.
4. Exit code 1 means at least one person has no rule. Do not share until the user has decided.

The RLS table has exactly the columns `email, column, value`: `column` is any column of the data listed in the dashboard's `rls_columns` (region, team, store …). Several rows for one person are OR-combined. `value` `*` means every value of that column. It is `permissions.csv` in the work folder (`RLS_TABLE` in `config.env`), a plain file the user can open in Excel or a text editor. Every real share copies it to `RLS_REMOTE` in the bucket, where earlier versions stay as history. To add rows use `rls/add.py` (see share-dashboard); to edit the whole table by hand, open `permissions.csv` or run `rls/edit.py` (opens an editor and checks the result).
