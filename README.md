# Marketing Campaign Planner

Plan campaigns, track real weekly results, forecast pacing, and produce a
client-ready report — free, local, and open source. No subscriptions, no
account, no API keys.

## The problem it fills

Freelancers and small-business marketers plan and track ad campaigns in
scattered spreadsheets, or pay for HubSpot Marketing Hub (about $890/month),
CoSchedule (from $19/month) or Uptempo (custom pricing). The free options
are thin: a single-page browser board (adigitools — manual entry only,
browser storage, no pacing, no break-even ROAS, no client report) or an
Excel template (Cellwise — numbers only, no planning workflow, no history).
No free, local, open-source tool plans campaigns, tracks real weekly
results, forecasts pacing, and produces a client-ready report. This is
that tool.

## Who it benefits

- **Freelancers** running ads for clients who need a weekly report they can
  send without a paid dashboard.
- **Small-business marketers** who want to know which campaign to scale,
  fix or pause — with the numbers to back the call.
- **Marketing agencies** managing several clients' campaigns in one place.
- **Anyone learning paid ads** who wants to practise on realistic data.

## Features

- **Campaigns** — add, list, show, update and delete campaigns with
  channel (Google Ads, Meta, TikTok, LinkedIn, Email, SEO, Other), status,
  dates, budget, goal, target CPA and target ROAS. Validates end date >=
  start date, budget > 0 and known channels.
- **Weekly results** — log spend, impressions, clicks, conversions and
  revenue per campaign per week; import from a CSV export (ad-platform
  exports supported through header-alias matching: `cost` for spend,
  `impr` for impressions, and more). Bad rows are reported, good rows are
  imported.
- **Metrics engine** — CTR, CPC, CPA, ROAS, conversion rate and cost per
  lead; break-even ROAS from gross margin; pacing (spend-to-date vs budget
  x time elapsed, with projected month-end spend); and a verdict per
  campaign — **Scale / Keep / Fix / Pause** — with a reason for every
  verdict. All money is stored as integer cents, never floats, so totals
  never drift.
- **Budget reallocation planner** — given a total monthly budget, suggests
  moving money from underperforming campaigns to top performers, with
  exact dollar amounts and projected extra revenue. It never moves money
  from a campaign with too little data (under 2 weeks of results or under
  20 clicks) and says so explicitly.
- **Reports** — a dashboard (totals, per-channel rollup, alerts), a
  per-campaign report in Markdown or self-contained HTML (inline CSS, no
  JavaScript, bar charts as inline SVG), and CSV/JSON export. Reports
  contain real numbers from your data, never placeholders.
- **UTM builder** — build a tracked link from a base URL plus
  source/medium/campaign (optional term/content), with validation and a
  campaign-name normaliser (lowercase, hyphens).
- **Alerts** — overspend pacing, a campaign ending in under 7 days with
  unspent budget, no results logged in 14 days for a live campaign, and
  ROAS below target for 2+ consecutive weeks.
- **Persistence** — atomic JSON store: saves write to a temp file and then
  replace the store, with a `.bak` backup of the previous version, so a
  crash can never leave a half-written file.

## Technologies

Python 3.10+ standard library only. No dependencies, no network calls,
no API keys. Your data stays in a local JSON file you own.

## Installation

```bash
git clone https://github.com/hasnaat-anjum/marketing-campaign-planner.git
cd marketing-campaign-planner
# No dependencies to install — Python 3.10+ is all you need.
python3 -m campaign_planner --help
```

## How to use

Every command accepts `--store FILE` (default `campaigns.json` in the
current directory) before the subcommand.

```bash
# 1. Add a campaign
python3 -m campaign_planner campaign add "Spring Search" \
  --channel "Google Ads" --status live \
  --start 2026-11-02 --end 2026-11-30 \
  --budget 2000 --goal sales --target-cpa 25 --target-roas 3.0 --margin 40

# 2. List campaigns / show one with metrics, pacing and verdict
python3 -m campaign_planner campaign list
python3 -m campaign_planner campaign show "Spring Search" --as-of 2026-11-29

# 3. Log a week of results
python3 -m campaign_planner log "Spring Search" --week 2026-11-02 \
  --spend 450 --impressions 22500 --clicks 675 --conversions 18 --revenue 1440

# 4. Import a platform export (bad rows are reported, good rows imported)
python3 -m campaign_planner import-csv exports/meta-nov.csv

# 5. Dashboard, alerts, reports and export
python3 -m campaign_planner dashboard --as-of 2026-11-29
python3 -m campaign_planner alerts --as-of 2026-11-29
python3 -m campaign_planner report "Spring Search" --output report.md
python3 -m campaign_planner report "Spring Search" --format html --output report.html
python3 -m campaign_planner export --format csv --output results.csv

# 6. Budget reallocation and UTM links
python3 -m campaign_planner reallocate --budget 6300
python3 -m campaign_planner utm https://example.com/shoes \
  --source google --medium cpc --campaign "Spring Sale"
```

### All subcommands

| Command | What it does |
|---|---|
| `campaign add/list/show/update/delete` | Manage campaigns |
| `log` | Log one week of results for a campaign |
| `import-csv FILE` | Import weekly results from a CSV export |
| `dashboard [--as-of DATE]` | Totals, per-channel rollup, alerts |
| `report NAME [--format md/html] [--output FILE]` | Client-ready campaign report |
| `export [--format csv/json] [--output FILE]` | Export all results |
| `reallocate --budget DOLLARS` | Suggest budget moves + projected extra revenue |
| `utm URL --source S --medium M --campaign C` | Build a tracked UTM link |
| `alerts [--as-of DATE]` | Pacing, ending-soon and ROAS alerts |
| `seed` | Load the 6-campaign demo dataset |

## Demo

```bash
python3 -m campaign_planner --store demo.json seed
python3 -m campaign_planner --store demo.json dashboard --as-of 2026-11-29
python3 -m campaign_planner --store demo.json report "Google Search — Sneakers" --as-of 2026-11-29
python3 -m campaign_planner --store demo.json reallocate --budget 6300
```

The demo dataset is 6 campaigns across 4 channels over 4 weeks of
November 2026. Its headline numbers: **total spend $5,600.00, total
revenue $16,300.00, blended ROAS 2.91x**. Best campaign: Google Brand
Search (ROAS 8.00x, verdict Scale). Worst: LinkedIn B2B Leads (ROAS
1.09x, CPA $73.33, verdict Pause). The reallocation planner moves
$875.00 (Meta $375, TikTok $200, LinkedIn $300) to Email Welcome Series
($375) and Google Brand Search ($500), projecting $4,622.73 extra
revenue. Pre-generated outputs are in `examples/` — `sample_dashboard.txt`,
`sample_report.md` / `sample_report.html`, `sample_export.csv` /
`sample_export.json`, `demo_campaigns.json`, and
`sample_ad_platform_export.csv` (an import sample with alias headers and
one deliberately bad row).

## Running the tests

```bash
python3 run_tests.py
```

100 tests, standard library `unittest` only. They cover money math
(integer cents, no float drift), metrics edge cases (including zero
denominators), break-even ROAS, pacing, verdict rules, reallocation
rules (including the insufficient-data guard), CSV import (aliases and
bad rows), the UTM builder, store round-trip and `.bak` recovery, and
CLI end-to-end runs.

## Project structure

```
marketing-campaign-planner/
  campaign_planner/
    __init__.py      package version
    __main__.py      python -m campaign_planner entry point
    cli.py           argparse interface, all subcommands
    money.py         exact integer-cent money math
    metrics.py       CTR/CPC/CPA/ROAS, break-even ROAS, pacing, verdicts
    store.py         atomic JSON store + .bak backup, campaign CRUD
    importer.py      CSV import with header aliases + per-row errors
    reallocate.py    budget reallocation planner
    utm.py           UTM link builder + campaign-name normaliser
    alerts.py        pacing / ending-soon / stale / ROAS alerts
    reports.py       dashboard, Markdown + HTML reports, CSV/JSON export
    demo.py          6-campaign demo dataset
  tests/             unittest suite (100 tests)
  examples/          demo data, sample CSV, generated sample reports
  run_tests.py       test runner
```

## License

MIT — see [LICENSE](LICENSE). Copyright 2026 Hasnaat Anjum.
