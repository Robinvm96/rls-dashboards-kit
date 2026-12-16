---
name: share-dashboard
description: Share a dashboard with people who have no Claude account. Use for "share dashboard X with A, B, C", "send them a link", "give access". Builds one RLS-filtered page per person, uploads to Google Cloud Storage, grants IAM, prints fixed links.
---

# Share a dashboard

"Share dashboard X with A, B and C" becomes: show RLS, build one page per person, upload, grant access, print links.

## Rule that always applies

Row-level security ALWAYS applies. Skip it only if the user says, for THIS share, explicitly that RLS should not apply ("without RLS", "everyone should see everything"). Even then ask once and name the consequence: "Then A, B and C see all data of all regions. Is that intended?" Only after a yes use `--without-rls`. Phrases like "quickly", "just", or "for everyone" do NOT mean without RLS.

## Find the kit

Work in the user's **work folder**: the folder with `CLAUDE.md` and `config.env` (made by `install.sh`, usually `~/rls-dashboards`). If the current folder is not it, read its path from `~/.config/rls-dashboards/kit_path`. If neither exists, suggest running `bash install.sh` from the starter kit once. Run every command below from the work folder. The permission table is `permissions.csv` there (`RLS_TABLE` in `config.env`); `gcs/share.py` copies it to the bucket (`RLS_REMOTE`) on every real share. Use `python3`, or `python` on Windows.

## Steps

1. **Dashboard and people.** People as email addresses of their Google accounts. If an address is missing, ask; never guess.
2. **Permissions named in the request become rows in the RLS table.** "Anna may only see Region 1", "Ben sees team Sales", "Carla sees everything in region": for each, find the matching column and value in the data and add a row, first as a dry run:
   ```bash
   python3 rls/add.py --dashboard <name> --person anna@example.com --value "Region 1"          # column is searched
   python3 rls/add.py --dashboard <name> --person anna@example.com --column team --value Sales
   python3 rls/add.py --dashboard <name> --person carla@example.com --column region --value "*"
   ```
   Show the user what would be written (`email | column | value`), then run the same command with `--apply`. If the value is ambiguous or unknown, the script says so: ask instead of guessing. People who are already in the table keep their rows; a new row widens what they see (rows are OR-combined), so say that when it applies.
3. **Check RLS** with the check-rls skill and show the table. Do not share with people who have no rule.
4. **Confirm before changing the cloud.** Uploading and granting access change the user's real Google Cloud project. Get an explicit yes before the first real run in a session. A dry run is always fine.
5. **Share:**
   ```bash
   # dry run (prints every gcloud command)
   python3 gcs/share.py --dashboard <name> --person a@example.com --person b@example.com --yes
   # for real
   python3 gcs/share.py --dashboard <name> --person a@example.com --person b@example.com --yes --apply
   ```
   Each person gets `people/<person>/<name>.html`: the shared template with their own filtered data embedded. An IAM condition lets them read only `people/<person>/`.
6. **Give the links**, one per person: `https://storage.cloud.google.com/<bucket>/people/<person>/<name>.html`. Tell them:
   - open it signed in with exactly the Google account that was shared; with several accounts signed in, Google uses the first one and shows "403 Forbidden" (a private window helps);
   - the link never changes, so it can be bookmarked; updates appear under the same address.
7. **Update** means running the same command again. The binding already exists, the page is overwritten, the previous version is kept by Object Versioning.
8. New IAM grants can take from a few seconds up to a few minutes. If a fresh link shows 403, wait and retry before debugging.

## Revoke access

```bash
python3 gcs/revoke.py --person a@example.com          # dry run
python3 gcs/revoke.py --person a@example.com --apply  # for real, after the user confirms
```
