# Market watch

A free, self-updating dashboard: US recession risk, the AI trade and UK recession risk, with an overall status for each.

- **Hosting:** GitHub Pages (free, public repository).
- **Data:** 12 gauges, chosen by backtesting against past recessions. 7 refresh daily: 5 from FRED, UK vacancies from the ONS and UK mortgage approvals from the Bank of England. The other 5 are edited by hand, because their sources are paid surveys, news reports, or spreadsheets without a simple data feed. Each card is tagged Auto or Manual.
- **Each Overview card shows** an economy temperature from 0 to 100: how close that area's gauges are, on average, to their warning levels (60 = at watch, 100 = at warning), with its last 12 months.
- **Each gauge shows** its status, a one-year chart with the watch and warning zones shaded, and an arrow for the change on last month. Automatic gauges use a 3-month average, which in testing roughly halved how often a status flipped without delaying warnings.

## Set it up (about 20 minutes)

1. **Get a FRED API key.** Free: create an account at https://fred.stlouisfed.org and request a key at https://fred.stlouisfed.org/docs/api/api_key.html.
2. **Create a GitHub repository.** Sign in at https://github.com, click **New repository**, make it **Public**, and create it.
3. **Upload the files.** In the new repository, click **uploading an existing file** and drag in `index.html`, `README.md`, and the `data` and `scripts` folders.
4. **Add the workflow file.** The `.github` folder is hidden on most computers, so create it by hand: **Add file > Create new file**, name it `.github/workflows/update.yml`, paste in the contents of that file from this package, and commit.
5. **Add the key as a secret.** **Settings > Secrets and variables > Actions > New repository secret**. Name: `FRED_API_KEY`. Value: your key.
6. **Turn on Pages.** **Settings > Pages > Build and deployment > Source: GitHub Actions**.
7. **Run it once.** **Actions > Update data and deploy > Run workflow**. When it finishes, your site is at `https://YOUR-USERNAME.github.io/REPOSITORY-NAME/`.

From then on it refreshes every day at 13:17 UTC, and redeploys whenever you commit a change. The ONS data needs no key.

## Update the manual gauges

Open `data/gauges.json` on GitHub, click the pencil icon, change the `value` and `as_of` of a gauge, and commit. The site redeploys in about a minute.

Also set `period` to the month the reading covers, for example `"period": "2027-01"`. The next run records it in `data/manual_history.json`, which keeps every manual reading by month: that file drives the manual gauges' charts and trend arrows. You can also edit it directly to add or correct past readings.

The watch and warning levels live in the same file, so you can tune them there too.

## Use your own domain (optional)

Buy a domain from any registrar. In **Settings > Pages > Custom domain**, enter it, then add the DNS record GitHub shows you at your registrar.

## Preview on your computer

Open a terminal in this folder and run `python -m http.server`, then visit http://localhost:8000. Opening `index.html` directly won't work, because browsers block it from reading the data files.

## Notes

- Your API key stays in GitHub's encrypted secrets. It is never in the page or the repository.
- If one series fails on a given day, that gauge keeps its previous value. The Actions log names any series that failed.
- UK payrolls and PMI are manual. Payrolls are published only as ONS spreadsheets, and the PMI's history is paid.
- The thresholds are rules of thumb, not official lines. This is a monitoring tool, not investment advice.
