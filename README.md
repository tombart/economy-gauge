# Market watch

A free, self-updating dashboard: US recession risk, the AI trade and UK recession risk, with an overall status for each.

- **Hosting:** GitHub Pages (free, public repository).
- **Data:** 10 of the 26 gauges refresh daily: 8 from FRED and 2 from the ONS (UK claimant count and vacancies). The rest are edited by hand, because their sources are paid surveys, news reports, or official sites without a simple data feed. Each card is tagged Auto or Manual.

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

The watch and warning levels live in the same file, so you can tune them there too.

## Use your own domain (optional)

Buy a domain from any registrar. In **Settings > Pages > Custom domain**, enter it, then add the DNS record GitHub shows you at your registrar.

## Preview on your computer

Open a terminal in this folder and run `python -m http.server`, then visit http://localhost:8000. Opening `index.html` directly won't work, because browsers block it from reading the data files.

## Notes

- Your API key stays in GitHub's encrypted secrets. It is never in the page or the repository.
- If one series fails on a given day, that gauge keeps its previous value. The Actions log names any series that failed.
- UK payrolls, gilt yields, mortgage approvals, PMI, consumer confidence and insolvencies are manual for now. Payrolls, gilt yields and mortgage approvals have free official data (ONS and Bank of England) and could be automated later.
- The thresholds are rules of thumb, not official lines. This is a monitoring tool, not investment advice.
