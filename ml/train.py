"""Train and compare the place scorers (decided 9 Nov):
  - baseline             hand-written formula (ml/baseline.py), no training
  - logistic regression  expected winner: simplest, explainable
  - random forest

How the test works (repeated 5-fold cross-validation at TRIP level):
  The trips are split into 5 groups (each group has trips from every province). Train on 4
  groups, test on the 5th, which the model has never seen. Rotate so every group is tested
  once, then repeat everything 5 times with different splits: 25 test rounds per model.
  All rows of one trip always stay together, so the model is never tested on a trip it saw.

Choosing: the simplest model whose NDCG@10 is within one standard error of the best one.
Then that model is trained again on ALL trips and saved.

Note on price_rel: it compares a place's price with other PLACES in the province. It never
looks at the trips or the picked column, so it cannot leak test answers into training.

Run (from the repo root):
    python -m ml.train --practice          # preview data: saves to data/training/ (not Git)
    python -m ml.train                     # real data: saves to ml/models/ + version note
"""
import argparse
import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml import baseline
from ml.evaluate import K, evaluate_trips
from ml.features import FEATURES

ROOT = Path(__file__).resolve().parent.parent
N_SPLITS = 5
N_REPEATS = 5
MAIN_SCORE = f"ndcg@{K}"
SIMPLEST_FIRST = ["logistic_regression", "random_forest"]


def make_models(seed=42):
    """Small preset settings. class_weight='balanced' because most rows are picked = 0."""
    return {
        "logistic_regression": make_pipeline(
            SimpleImputer(strategy="median"), StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=1000)),
        "random_forest": make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestClassifier(n_estimators=300, min_samples_leaf=5,
                                   class_weight="balanced", random_state=seed, n_jobs=-1)),
    }


def usable_features(table):
    """Features that have at least one value (visit_duration_min is empty for now)."""
    return [f for f in FEATURES if f in table.columns and table[f].notna().any()]


def cross_validate(table, features):
    """Return one row per (model, repeat, fold) with the average score over the test trips."""
    trips = table.groupby("trip_id", sort=False)["province"].first().reset_index()
    rows = []
    for repeat in range(N_REPEATS):
        folds = StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=repeat)
        for fold, (train_idx, test_idx) in enumerate(folds.split(trips, trips["province"])):
            train_ids = set(trips.loc[train_idx, "trip_id"])
            train = table[table["trip_id"].isin(train_ids)]
            test = table[~table["trip_id"].isin(train_ids)]

            scores = {"baseline": baseline.score(test)}
            for name, model in make_models(seed=repeat).items():
                model.fit(train[features], train["picked"])
                scores[name] = model.predict_proba(test[features])[:, 1]

            for name, s in scores.items():
                result = evaluate_trips(test, s).drop(columns="trip_id").mean()
                rows.append({"model": name, "repeat": repeat, "fold": fold, **result.to_dict()})
    return pd.DataFrame(rows)


def summarize(rounds):
    metrics = [c for c in rounds.columns if c not in ("model", "repeat", "fold")]
    summary = rounds.groupby("model")[metrics].agg(["mean", "std"])
    summary.columns = [f"{m}_{stat}" for m, stat in summary.columns]
    summary[f"{MAIN_SCORE}_se"] = summary[f"{MAIN_SCORE}_std"] / np.sqrt(N_SPLITS * N_REPEATS)
    order = ["baseline"] + SIMPLEST_FIRST
    return summary.reindex([m for m in order if m in summary.index])


def choose_model(summary):
    """Simplest model within one standard error of the best (baseline is not a candidate)."""
    models = summary.loc[SIMPLEST_FIRST]
    best = models[f"{MAIN_SCORE}_mean"].idxmax()
    bar = models.loc[best, f"{MAIN_SCORE}_mean"] - models.loc[best, f"{MAIN_SCORE}_se"]
    for name in SIMPLEST_FIRST:
        if models.loc[name, f"{MAIN_SCORE}_mean"] >= bar:
            return name, best
    return best, best


def explain(model, name, features):
    """What the model learned: which clues matter most."""
    if name == "logistic_regression":
        weights = model[-1].coef_[0]
        return pd.Series(weights, index=features, name="weight (scaled)").sort_values(key=abs,
                                                                                    ascending=False)
    importances = model[-1].feature_importances_
    return pd.Series(importances, index=features, name="importance").sort_values(ascending=False)


def latest_table():
    tables = sorted((ROOT / "data/training").glob("training_table_*.csv"))
    if not tables:
        raise SystemExit("No training table found. Run: python -m ml.build_dataset")
    return tables[-1]


def next_version(models_dir):
    existing = sorted(models_dir.glob("place_scorer_v*.joblib"))
    return len(existing) + 1


def write_report(path, table_path, table, features, summary, chosen, best, weights, practice):
    fmt = summary.copy()
    lines = [
        f"# Training report ({date.today()})" + (" — PRACTICE RUN" if practice else ""),
        "",
    ]
    if practice:
        lines += ["> Practice run on preview data (unreviewed trips, Draft places, known duplicates).",
                  "> These numbers show the code works. Do not report them as results.", ""]
    lines += [
        f"- Training table: `{table_path.name}`",
        f"- Trips: {table['trip_id'].nunique()} · Rows: {len(table)} · Picked: {int(table['picked'].sum())}",
        f"- Features used: {', '.join(features)}",
        f"- Test: {N_REPEATS} × {N_SPLITS}-fold cross-validation by trip ({N_REPEATS * N_SPLITS} rounds)",
        "",
        "## Scores (mean ± standard deviation over the 25 rounds)",
        "",
        f"| Model | Recall@{K} | NDCG@{K} | Match@n |",
        "|---|---|---|---|",
    ]
    for name, r in fmt.iterrows():
        lines.append(f"| {name} | {r[f'recall@{K}_mean']:.3f} ± {r[f'recall@{K}_std']:.3f} | "
                     f"{r[f'ndcg@{K}_mean']:.3f} ± {r[f'ndcg@{K}_std']:.3f} | "
                     f"{r['match@n_mean']:.3f} ± {r['match@n_std']:.3f} |")
    lines += [
        "",
        f"Best {MAIN_SCORE}: **{best}**. Chosen (simplest within one standard error): **{chosen}**.",
        "",
        f"## What {chosen} learned",
        "",
        "| Feature | Value |",
        "|---|---|",
        *[f"| {f} | {v:.3f} |" for f, v in weights.items()],
        "",
    ]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Train and compare the place scorers.")
    parser.add_argument("--table", help="training table CSV (default: newest in data/training)")
    parser.add_argument("--practice", action="store_true",
                        help="preview data: save the model and report in data/training/, not ml/models/")
    args = parser.parse_args(argv)

    table_path = Path(args.table) if args.table else latest_table()
    table = pd.read_csv(table_path, dtype={"trip_id": str, "place_id": str})
    features = usable_features(table)
    print(f"Table: {table_path.name}  ({table['trip_id'].nunique()} trips, {len(table)} rows)")
    print(f"Features: {', '.join(features)}")

    rounds = cross_validate(table, features)
    summary = summarize(rounds)
    chosen, best = choose_model(summary)

    final = make_models()[chosen].fit(table[features], table["picked"])
    weights = explain(final, chosen, features)

    stamp = date.today().isoformat()
    if args.practice:
        out = ROOT / "data/training"
        model_path = out / f"practice_model_{stamp}.joblib"
        report_path = out / f"train_report_{stamp}_practice.md"
        version = "practice"
    else:
        out = ROOT / "ml/models"
        version = f"v{next_version(out)}"
        model_path = out / f"place_scorer_{version}.joblib"
        report_path = out / f"train_report_{version}.md"
    out.mkdir(parents=True, exist_ok=True)
    rounds.to_csv(out / f"cv_rounds_{version if not args.practice else stamp + '_practice'}.csv",
                  index=False)

    scores = summary.loc[chosen, [c for c in summary.columns if c.endswith("_mean")]].round(4)
    joblib.dump({"model": final, "features": features, "version": version, "model_type": chosen,
                 "trained_on": table_path.name, "date": stamp, "cv_scores": scores.to_dict()},
                model_path)
    write_report(report_path, table_path, table, features, summary, chosen, best, weights,
                 args.practice)

    print()
    print(summary[[c for c in summary.columns if c.endswith("_mean")]].round(3).to_string())
    print(f"\nChosen: {chosen} (best {MAIN_SCORE}: {best})")
    print(f"Saved model:  {model_path.relative_to(ROOT)}")
    print(f"Saved report: {report_path.relative_to(ROOT)}")
    if not args.practice:
        print("Next: copy the scores into ml/models/README.md (version note) and commit.")
    print(json.dumps({"what_it_learned": weights.round(3).to_dict()}, indent=1))


if __name__ == "__main__":
    main()
