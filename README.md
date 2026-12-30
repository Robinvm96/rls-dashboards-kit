# RLS Dashboards starter kit

New Claude prompts, tools and skills, regularly: [subscribe to Prompt & Practice](https://promptandpracticeai.substack.com/subscribe).

Build dashboards by chatting with Claude, and share them with people who don't have a Claude account. Every person only sees their own rows: row-level security (RLS) is on by default.

- **One template per dashboard**, one page per person. When you share, the kit takes the template, filters the data with your RLS table and writes that person's numbers into their copy. Nobody's page contains anybody else's data.
- **Google Cloud Storage** holds the pages in a private bucket. Each person signs in with their Google account and can read only their own folder.
- **Fixed links.** `https://storage.cloud.google.com/<bucket>/people/<person>/<dashboard>.html` never changes. Bookmark it once; updates appear under the same address.
- **One work folder** (`~/rls-dashboards`) that you open in Claude Code: `CLAUDE.md` with your settings and rules, `permissions.csv`, your data and dashboards, and the Claude skills.
- **One permission table**, `permissions.csv`: `email | column | value`. Any column of your data works: region, team, store, customer. Open it in Excel or a text editor; every share copies it to your bucket, where old versions stay as history.
- **Three Claude skills:** create a dashboard from a question, check who would see what, and share: *"Share sales with Anna, she may only see Region 1"* adds the row to the table and publishes her page.

Everything in this kit uses made-up sample data (`example.com` addresses, invented stores and customers).

## What you need

- A Google account. That's it: a brand-new Gmail account works.
- On Windows: [Git for Windows](https://git-scm.com/download/win) (Claude Code on Windows needs it anyway; `install.cmd` installs it if missing). On macOS/Linux nothing extra.
- A payment method for Google Cloud. Google asks for one even for the free tier. Expected cost of this kit: cents per month or nothing; the bucket goes to `us-central1`, where the first 5 GB of storage are free.
- [Claude Code](https://claude.com/claude-code), to build and share dashboards by chat.

Python and the Google Cloud CLI are installed by `install.sh` if they are missing (via winget on Windows, Homebrew on macOS, apt or Google's installer on Linux).

## Install

Get the kit first: click **Code, Download ZIP** on this page and unzip it, or run `git clone https://github.com/Robinvm96/rls-dashboards-kit.git`.

**Windows:** double-click `install.cmd`. **macOS / Linux:** open a terminal in this folder and run

```bash
bash install.sh
```

It checks what you already have, adds only what is missing and asks before changing anything:

1. **Tools:** Python 3 and the Google Cloud CLI, installed if missing
2. **Sign-in:** asks whether to use the account gcloud is already signed in with; otherwise opens your browser for Google sign-in
3. **Project:** creates a new Google Cloud project `rls-dashboards-xxxxxx`. A brand-new account first accepts Google Cloud's terms; the script opens the page and waits.
4. **Billing:** lists the billing accounts your Google account can already use and lets you pick one, or opens the page to create a new one (or type an ID by hand). It waits until billing is on.
5. **Bucket and work folder:** a private bucket (IAM only, public access blocked, versioning on, old versions removed after 30 days) and your work folder `~/rls-dashboards` (on Windows `C:\Users\<you>\rls-dashboards`) with `CLAUDE.md`, `permissions.csv`, `data/`, `dashboards/`, the tools and the skills in `.claude/skills/`. The permission table starts with one example row: you, `region | Region 1` (the sample data has Region 1 to 4).
6. **Example dashboard:** publishes the example dashboard `sales` for you (you see Region 1 only) and prints its link and where your permission table is.

Running it again is safe: project, bucket and permission table from the first run (stored in `config.env`) are reused, and your own files in the work folder are never overwritten; only the tools and skills are refreshed. Read `install.sh` and `gcs/setup.sh` before running them.

## Connect Claude

Open the work folder in Claude Code:

```bash
cd ~/rls-dashboards && claude
```

Claude reads `CLAUDE.md` and finds the skills in `.claude/skills/` by itself; no plugin install needed. (The skills also come as a plugin in `plugin/`, if you prefer `/plugin marketplace add <kit folder>`.) Then just ask:

- *"Build a dashboard of revenue by month and store from data/raw_data.csv."*
- *"Who would see what if I share 'sales' with region1.lead@example.com?"*
- *"Share dashboard sales with anna@yourcompany.com, she may only see Region 2."*
- *"Change my row to Region 3 and share sales with me again."*

Claude runs the RLS check before every share, shows you the table and asks before changing anything in your cloud project. It only shares without RLS if you say so explicitly for that share, and then it asks once more.

## The permission (RLS) table

`permissions.csv` in your work folder, created by `install.sh`. `RLS_TABLE` in `config.env` points to it. Every real share also copies it to `gs://<your bucket>/rls/rls.csv` (`RLS_REMOTE`); the bucket keeps old versions, so every change to permissions stays traceable. (A table only in the bucket, `gs://…`, or a Google Sheet, `sheet:<id>`, also work as `RLS_TABLE`.)

After install it holds one example row for you. More rows could look like this:

| email | column | value |
|---|---|---|
| you@gmail.com | region | Region 1 |
| ceo.example@example.com | region | * |
| region1.lead@example.com | region | Region 1 |
| store.manager@example.com | store | S03 |
| store.manager@example.com | customer | C017 |

- One row allows every data row where `column` equals `value`. `column` is any column of your data that the dashboard lists under `rls_columns`: region, team, store, customer …
- `*` means every value of that column.
- Several rows for one person are combined with OR.
- **No row means no data.** A person who is not in the table gets no page.

Edit it any way you like: open `permissions.csv` in Excel or a text editor, let Claude edit it while sharing ("Anna may only see Region 1"), or run `python3 rls/edit.py` (opens it in an editor and checks it). The people you share dashboards with can't see the table: their access only covers their own folder `people/<their key>/` in the bucket.

One row at a time from the terminal:

```bash
python3 rls/add.py --dashboard sales --person anna@example.com --value "Region 1"          # finds the column
python3 rls/add.py --dashboard sales --person anna@example.com --value "Region 1" --apply  # writes it
```

## Use it without Claude

```bash
python3 rls/edit.py                                                      # open permissions.csv in an editor and check it
python3 rls/check.py --dashboard sales                                   # who sees what
python3 cube/build.py --dashboard sales --person region1.lead@example.com  # local preview in build/people/
python3 gcs/share.py --dashboard sales --person you@gmail.com            # dry run
python3 gcs/share.py --dashboard sales --person you@gmail.com --apply    # upload + grant access
python3 gcs/revoke.py --person you@gmail.com --apply                     # take it back
python3 -m unittest discover -s tests                                    # tests
```

## Your own data

1. Put your CSV in `data/` with one column per entity type you want to filter on.
2. Ask Claude to build a dashboard from it, or copy `dashboards/sales.cube.json` and `dashboards/sales.html` and adapt them.
3. Add people to the RLS table, check, share.

## Things worth knowing

- **Sign in with the right account.** With several Google accounts signed in, Google uses the first one and shows *403 Forbidden*. A private window with only the shared account solves it.
- **Why the data is inside each page:** a signed-in `storage.cloud.google.com` link redirects to a random `googleusercontent.com` address and drops anything after `?` or `#`. A single shared page therefore can't be told which person's data to load. Embedding the filtered data per person avoids that and needs no server.
- **New access can take a moment.** Usually seconds; we once waited about three minutes for a freshly created account.
- **Crossing rules can look odd.** If someone may see store S03 plus a single customer of store S06, the dashboard shows S06 with only that customer's revenue. `rls/check.py` warns you.
- People need a Google account (a free Gmail account works). They don't need a Claude account.

## Layout

```
install.sh                 one-time setup, creates the work folder ~/rls-dashboards
config.example.env         settings template (install.sh writes config.env)
data/                      sample data + generator
rls/                       check.py, add.py, edit.py, example_permissions.csv (used by the tests)
cube/                      RLS filtering, cube building, embedding, reading the table from the bucket
dashboards/                cube definition + HTML template per dashboard
gcs/                       bucket setup, share, revoke
plugin/                    the three skills (copied to .claude/skills/ in the work folder; also usable as a plugin)
tests/                     unit tests
```

## License

MIT, see [LICENSE](LICENSE).
