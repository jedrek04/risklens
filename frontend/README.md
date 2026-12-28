# 🖥️ RiskLens frontend

The web app for [RiskLens](../readme.md): build a portfolio, see its risk, read the report.

React 19 + Vite. Plain JavaScript, plain CSS, **no router and no state library**. The whole app is one `App.jsx` holding the shared state and three steps.

## The three steps

| Step | Page | What happens |
|---|---|---|
| **1. Build** | `BuildPage` | Search the asset list, add up to 12 assets, set weights (donut chart + total bar) and model settings: horizon, simulations, history. |
| **2. Analyse** | `AnalysisPage` | Runs risk, anomaly and sentiment analyses. Shows KPI tiles, fan chart, volatility bars, risk share per asset, a correlation heatmap, a calendar of unusual days and a sentiment gauge with headlines. |
| **3. Report** | `ReportPage` | Sends the results to the API and shows the written report, a verification panel (which numbers were checked) and the raw numbers behind it. |

Sign-in is Google through Firebase. If your email is not on the `allowed_users` list, the app tells you so.

## Run it

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
npm test           # logic tests, no browser needed
npm run build      # production build in dist/
```

> 💡 `npm run dev` sends `/api` calls to the **deployed** gateway (`risklens-web`), so you sign in with Google and need to be on the `allowed_users` list, just like a real user. To use another gateway, set `RISKLENS_GATEWAY_URL` before starting.

**Firebase config.** Sign-in needs the web app settings in `src/config.js` (`apiKey`, `appId`, copied from the Firebase console). They are public identifiers, not secrets.

**Asset list.** It comes from `src/data/tickers.json`, generated from the backend. After changing the backend ticker list, run from the repo root:

```bash
python scripts/export_tickers.py
```

## How the code is organised

```
src/
  main.jsx             starts React
  App.jsx              shared state, shows step 1, 2 or 3
  config.js            limits: max assets, horizon, simulations, history
  api.js               all backend calls (with the sign-in token) + error messages
  firebase.js          Google sign-in
  pages/               one file per step (Build, Analysis, Report)
  components/
    TopBar.jsx         the step buttons
    build/             everything on the Build screen
    analysis/          cards of the Analyse screen (charts, calendar, sentiment)
    report/            report page, verification panel, raw numbers view
  hooks/
    useAuth.js         Google sign-in and the access check
    useAnalysis.js     runs the analyses + report, keeps their state
  lib/                 plain functions, no React, all tested
    portfolio.js       add, remove, fill, totals, the API request
    search.js          asset search and group counts
    settings.js        checks the model settings
    calendar.js        puts unusual days on one time axis
    riskShare.js       share of portfolio risk per asset
    sentiment.js       gauge angle, status texts, safe headline links
    report.js          links numbers in the report text to their source data
    color.js, colors.js  colour scales and portfolio slot colours
  styles/global.css    colours, fonts, shared look
  data/tickers.json    generated, do not edit by hand
```

**Changing things:**
- *Look:* edit the CSS next to the component.
- *A rule* (e.g. the maximum number of assets): edit `config.js` or the matching file in `lib/`, then run `npm test`.

## Design notes

- Charts (donut, fan chart, sparklines, gauge, heatmap) are drawn by hand in SVG, so there is no chart library to learn.
- Logic lives in `lib/` as plain functions so it can be tested without a browser.
- The report page links every number in the text to the data it came from, so you can see where it was taken from.
