# Tos-Tov-AI

Data cleaning, AI training and the AI service for **Tos Tov** (Group 22 capstone).

The AI trip generator has two parts:

1. **Place selection** (machine learning): a model scores how well each place fits the
   user's request; the best places within budget and time are picked.
2. **Route optimization** (algorithm): each day's places are put in the shortest order,
   starting and ending at the hotel.

## What lives where

| Thing | Where |
|---|---|
| Places + reference trips (master copy) | Google Sheet |
| Training data snapshots (dated CSVs) | Drive `data/` folder |
| Code + small trained model file | **this repo** |
| Passwords and keys | `secrets/`, `.env`, Render env vars, GitHub Secrets — **never in Git** |

## Folder structure

```
run_pipeline.py        data cleaning: one command
pipeline/              cleaning steps (load, fix, checks, duplicates, outliers, export, report)
config/                cleaning rules and settings (edit here, not in the code)
tests/                 python -m pytest -q
ml/
  validate_trips.py    checks reference trips against places_clean.csv
  build_dataset.py     reference trips -> training table (one row per trip x candidate place)
  features.py          shared feature function (training AND the service use this)
  baseline.py          rule-based scorer (no ML) - the score to beat
  train.py             logistic regression + random forest, 5x5 cross-validation
  evaluate.py          NDCG@K, Recall@K, trip-level checks
  route.py             nearest-neighbour + 2-opt route ordering
  models/              trained .joblib + version note
service/
  app.py               FastAPI: POST /ai/trips, POST /ai/warmup (Capstone II)
data/                  local working copies only (not committed)
secrets/               never committed
.github/workflows/     optional: run the cleaning on GitHub
```

## Build order

| # | File | Status |
|---|---|---|
| 1 | Cleaning pipeline | Done |
| 2 | `ml/validate_trips.py` | Next: after the reference-trip review |
| 3 | `ml/features.py` + `ml/build_dataset.py` | |
| 4 | `ml/baseline.py` | |
| 5 | `ml/train.py` + `ml/evaluate.py` | Capstone I weeks 6-9 |
| 6 | `ml/route.py` | |
| 7 | `service/app.py` | Capstone II Sprint 5 |

## Set up (once)

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate      Mac/Linux:  source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q          # should say: 28 passed
```

---

## Data cleaning

Run it after every collection batch. It fixes simple formatting automatically, lists every
other problem for the collector who entered it, and exports only finished, error-free places.

```
Google Sheet (merge_all_places) -> run_pipeline.py -> data/clean/    (for the database and the AI)
        ^                                          -> data/reports/  (what to fix, per collector)
        └── collectors fix their rows in the sheet, then run it again
```

### Rules
1. **The Google Sheet is the master copy.** The script only reads the places tab; the one tab it writes is `Issues`.
2. **Formatting is fixed automatically, decisions are not.** Spaces, spelling of categories/units/provinces,
   the "°" in coordinates, source separators and vibe mapping are fixed and logged. Prices, duplicates,
   coordinates and sources are only flagged.
3. **Only `Accepted` places with no errors are exported.** Drafts are checked but never exported. Warnings don't block export.
4. **Same input, same output.** Run it as often as you like. `place_id` is never changed.

### Run it

| Command | What it does |
|---|---|
| `python run_pipeline.py --csv data/raw/places.csv` | Clean a CSV export (File → Download → CSV), no Google login needed |
| `python run_pipeline.py --sheet` | Download the places tab and clean it |
| `python run_pipeline.py --sheet --write-issues-tab` | Same, and update the `Issues` tab in the sheet |

### What you get

| File | What it is |
|---|---|
| `data/clean/places_clean.csv` | Accepted, error-free places. **The database and the AI use this file.** |
| `data/clean/place_vibes.csv` | One row per place and vibe (`vibe_id` matches the vibes tab) |
| `data/raw/places_<date_time>.csv` | Untouched copy of what was downloaded (`--sheet` only) |
| `data/reports/<date_time>/summary.md` | Totals, issues per collector and per rule, AI readiness per province |
| `data/reports/<date_time>/issues.csv` | Every problem: place, collector, severity, rule, value, how to fix |
| `data/reports/<date_time>/issues_by_collector/<name>.csv` | The same, one file per collector |
| `data/reports/<date_time>/changelog.csv` | Every automatic fix: old value, new value, rule |

**Errors** block a place from export (missing values, duplicates, coordinates outside the province...).
**Warnings** need a human look (wide price ranges, weak sources, outliers...).

### How to fix a flagged problem

| Situation | Where to fix it |
|---|---|
| Wrong or missing value | **In the Google Sheet**, then run again |
| Duplicate place | In the sheet: set one row's `status` to `Rejected` (never delete rows) |
| Urgent fix, collector not available | Add a line to `config/overrides.csv` (applied on every run, and logged) |
| Warning checked and the value is correct | Add `place_id,rule` to `config/ignore.csv` so it stops showing |

Never edit files in `data/clean/` by hand: the next run overwrites them. Errors cannot be ignored, only fixed.

`config/overrides.csv` example:
```
place_id,column,new_value,reason,added_by
5,description_en,"A contemporary art gallery showing work by Khmer artists.",value was in wrong column,Cupid
```
`config/ignore.csv` example:
```
place_id,rule,reason,checked_by
238,price_outlier,real luxury island resort,Cupid
247,location_outlier,Phnom Kulen is a real day trip,Cupid
```

### Change the rules

All rules live in `config/rules.yaml`: column names, allowed categories/units/provinces, the 10 vibes,
vibe mapping, province boxes, thresholds, severity of each rule and the AI minimum per province.

**Team decisions currently set to these defaults:**

| Decision | Default | Where |
|---|---|---|
| "Historical" vibe | Mapped to Cultural | `vibe_map` |
| "Relaxing" vibe | Mapped to Peaceful | `vibe_map` |
| Verified = Yes needs | 2 sources, not only maps/search/social media | `checks.min_sources`, `checks.generic_sources` |
| Price means | Entry fee only (wide ranges are flagged) | `checks.wide_range_ratio` |
| Places a province needs for the AI | 20 attractions, 15 dining, 6 hotels | `ai_province_minimum` |

### Connect to Google Sheets (once)

The script logs in as a **service account** (a free robot Google account).

1. Go to [console.cloud.google.com](https://console.cloud.google.com), create a project (e.g. `tos-tov-data`). No billing needed.
2. **APIs & Services → Library** → **Google Sheets API** → **Enable**.
3. **IAM & Admin → Service Accounts → Create service account** (name: `tos-tov-cleaner`), skip the roles → **Done**.
4. Open it → **Keys → Add key → Create new key → JSON**. A `.json` file downloads.
5. Rename it `service_account.json` and put it in `secrets/`. **Never commit or share it.**
6. Copy the service account's email (ends in `iam.gserviceaccount.com`). In the Google Sheet → **Share** →
   paste it → **Editor** (needed only to write the `Issues` tab).
7. Test: `python run_pipeline.py --sheet`

The sheet ID and tab name are in `config/settings.yaml`.

### Run it on GitHub (optional)

1. Repo **Settings → Secrets and variables → Actions → New repository secret**:
   name `GSHEET_SERVICE_ACCOUNT_JSON`, value = the whole contents of `service_account.json`.
2. **Actions** tab → **Clean places data** → **Run workflow**. Download the report from the run page.

---

## Team rules

- Nobody pushes straight to `main`: work on a branch, open a pull request, one teammate reviews.
- `ml/features.py` is shared by training and the live service. Change it only with a pull request,
  and retrain the model after any change.
- Before every commit, check `git status`: no `secrets/` files, no `.env`, nothing from `data/`.
