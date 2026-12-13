"""Train and evaluate the Retail Demand & Sales Intelligence forecasting models.

Reproduces the exact feature engineering, train/test split, and models from
NootBook.ipynb and exports lightweight artifacts for app.py.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "sales.db"
ARTIFACTS_DIR = BASE_DIR / "artifacts"


def load_base_dataframe(db_path: Path) -> pd.DataFrame:
    """Load the joined sales dataset from SQLite and add calendar columns."""
    with closing(sqlite3.connect(db_path)) as con:
        df = pd.read_sql(
            """
            SELECT s.sale_id, w.week_start AS date, s.store_id, st.state_id,
                   s.item_id, i.dept_id, i.cat_id,
                   s.units_sold, s.sell_price, s.revenue, w.event_days,
                   CASE st.state_id
                       WHEN 'CA' THEN w.snap_ca
                       WHEN 'TX' THEN w.snap_tx
                       ELSE w.snap_wi
                   END AS snap_days
            FROM sales s
            JOIN stores st ON st.store_id = s.store_id
            JOIN items i ON i.item_id = s.item_id
            JOIN weeks w ON w.wm_yr_wk = s.wm_yr_wk
            """,
            con,
            parse_dates=["date"],
        )
    df["month"] = df["date"].dt.month
    df["year"] = df["date"].dt.year
    df["week_of_year"] = df["date"].dt.isocalendar().week.astype(int)
    return df


def build_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add date-aligned lag features (1, 2, 3, 4, 52 weeks) and 4-week rolling mean."""
    df = df.sort_values(["store_id", "item_id", "date"]).reset_index(drop=True)
    history = df[["store_id", "item_id", "date", "units_sold"]]
    for k in [1, 2, 3, 4, 52]:
        old = history.copy()
        old["date"] = old["date"] + pd.Timedelta(weeks=k)
        old = old.rename(columns={"units_sold": f"lag{k}"})
        df = df.merge(old, on=["store_id", "item_id", "date"], how="left")
    df["mean4"] = (df["lag1"] + df["lag2"] + df["lag3"] + df["lag4"]) / 4.0
    return df


def attach_target_history(latest, history):
    """Match target minus 52 weeks, i.e. last observation minus 51 weeks."""
    keys = ["store_id", "item_id"]
    prior = history[keys + ["date", "units_sold"]].copy()
    prior["last_date"] = prior.pop("date") + pd.Timedelta(weeks=51)
    prior.rename(columns={"units_sold": "next_lag52"}, inplace=True)
    return latest.merge(prior, how="left", on=keys + ["last_date"], validate="one_to_one")


def main() -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading data from sales.db...")
    df = load_base_dataframe(DB_PATH)
    df = build_lag_features(df)

    data = df.dropna(subset=["sell_price", "lag1", "lag2", "lag3", "lag4", "lag52"]).copy()
    train = data[data["date"] < "2015-05-01"].copy()
    test = data[data["date"] >= "2015-05-01"].copy()

    print(f"Train rows: {len(train):,} ({train['date'].min().date()} to {train['date'].max().date()})")
    print(f"Test rows:  {len(test):,} ({test['date'].min().date()} to {test['date'].max().date()})")

    id_cols = ["store_id", "state_id", "item_id", "dept_id", "cat_id"]
    number_cols = [
        "week_of_year",
        "month",
        "event_days",
        "snap_days",
        "sell_price",
        "lag1",
        "lag2",
        "lag3",
        "lag52",
        "mean4",
    ]
    feature_cols = number_cols + id_cols

    id_codes: dict[str, dict[str, int]] = {}
    tree_train = train[feature_cols].copy()
    tree_test = test[feature_cols].copy()
    for col in id_cols:
        codes = {val: idx for idx, val in enumerate(sorted(data[col].unique()))}
        id_codes[col] = codes
        tree_train[col] = tree_train[col].map(codes)
        tree_test[col] = tree_test[col].map(codes)

    lin_train = pd.get_dummies(train[feature_cols], columns=id_cols)
    lin_test = pd.get_dummies(test[feature_cols], columns=id_cols).reindex(
        columns=lin_train.columns, fill_value=0
    )

    y_train = train["units_sold"]
    y_test = test["units_sold"]

    predictions: dict[str, np.ndarray] = {
        "Rule: same as last week": test["lag1"].to_numpy(),
        "Rule: same week last year": test["lag52"].to_numpy(),
        "Rule: average of last 4 weeks": test["mean4"].to_numpy(),
    }

    print("Training Linear Regression...")
    linear = LinearRegression().fit(lin_train, y_train)
    predictions["Linear Regression"] = linear.predict(lin_test)

    print("Training Random Forest...")
    forest = RandomForestRegressor(
        n_estimators=40,
        max_depth=12,
        min_samples_leaf=20,
        max_samples=0.5,
        random_state=42,
    )
    forest.fit(tree_train, y_train)
    predictions["Random Forest"] = forest.predict(tree_test)

    print("Training HistGradientBoostingRegressor...")
    boost = HistGradientBoostingRegressor(
        max_iter=300,
        learning_rate=0.06,
        max_depth=8,
        random_state=42,
    )
    boost.fit(tree_train, y_train)
    predictions["Gradient Boosting"] = boost.predict(tree_test)

    rows = []
    for name, raw_pred in predictions.items():
        p = np.clip(raw_pred, 0, None)
        predictions[name] = p
        rows.append(
            {
                "model": name,
                "type": "Baseline Rule" if name.startswith("Rule:") else "ML Model",
                "MAE": round(float(mean_absolute_error(y_test, p)), 2),
                "RMSE": round(float(np.sqrt(mean_squared_error(y_test, p))), 2),
                "R2": round(float(r2_score(y_test, p)), 3),
            }
        )

    results_df = pd.DataFrame(rows)
    print("\n=== Evaluation Results ===")
    print(results_df.to_string(index=False))

    # Category-level error comparison: Gradient Boosting vs best baseline rule
    best_rule_name = results_df.query("type == 'Baseline Rule'").sort_values("RMSE").iloc[0]["model"]
    cat_check = test[["cat_id"]].copy()
    cat_check["gb_abs_err"] = np.abs(predictions["Gradient Boosting"] - y_test.to_numpy())
    cat_check["rule_abs_err"] = np.abs(predictions[best_rule_name] - y_test.to_numpy())
    cat_summary = (
        cat_check.groupby("cat_id")[["gb_abs_err", "rule_abs_err"]]
        .mean()
        .round(2)
        .reset_index()
        .to_dict(orient="records")
    )

    # Save Gradient Boosting model artifact
    model_bundle = {
        "model": boost,
        "id_codes": id_codes,
        "feature_cols": feature_cols,
        "number_cols": number_cols,
        "id_cols": id_cols,
    }
    joblib.dump(model_bundle, ARTIFACTS_DIR / "gb_model.joblib", compress=3)

    # Save metrics JSON
    gb_row = results_df[results_df["model"] == "Gradient Boosting"].iloc[0]
    rule_row = results_df[results_df["model"] == best_rule_name].iloc[0]
    metrics_payload = {
        "models": rows,
        "category_mae": cat_summary,
        "metadata": {
            "train_rows": int(len(train)),
            "test_rows": int(len(test)),
            "test_weeks": int(test.date.nunique()),
            "baseline": best_rule_name,
            "train_start": str(train["date"].min().date()),
            "train_end": str(train["date"].max().date()),
            "test_start": str(test["date"].min().date()),
            "test_end": str(test["date"].max().date()),
            "test_mean_units": round(float(y_test.mean()), 1),
            "mae_improvement_pct": round(float(100 * (1 - gb_row["MAE"] / rule_row["MAE"])), 1),
            "rmse_improvement_pct": round(float(100 * (1 - gb_row["RMSE"] / rule_row["RMSE"])), 1),
        },
    }
    (ARTIFACTS_DIR / "model_metrics.json").write_text(
        json.dumps(metrics_payload, indent=2), encoding="utf-8"
    )

    # Save latest valid state per (store_id, item_id) for live forecasting
    latest_state = (
        data.sort_values("date")
        .groupby(["store_id", "item_id"], as_index=False)
        .last()[
            [
                "store_id",
                "state_id",
                "item_id",
                "dept_id",
                "cat_id",
                "date",
                "week_of_year",
                "month",
                "sell_price",
                "event_days",
                "snap_days",
                "units_sold",
                "lag1",
                "lag2",
                "lag3",
                "lag4",
                "lag52",
                "mean4",
            ]
        ]
        .rename(columns={"date": "last_date", "units_sold": "last_units_sold"})
    )
    latest_state = attach_target_history(latest_state, df)
    latest_state["last_date"] = latest_state["last_date"].dt.strftime("%Y-%m-%d")
    latest_state.to_csv(ARTIFACTS_DIR / "latest_item_store_state.csv", index=False)

    # Save weekly aggregated actual vs predicted for test period
    test_eval = test[["date", "state_id", "cat_id", "units_sold"]].copy()
    test_eval["predicted_gb"] = predictions["Gradient Boosting"]
    test_eval["predicted_rule"] = predictions[best_rule_name]
    weekly_eval = (
        test_eval.groupby(["date", "state_id", "cat_id"], as_index=False)[
            ["units_sold", "predicted_gb", "predicted_rule"]
        ]
        .sum()
    )
    weekly_eval["date"] = weekly_eval["date"].dt.strftime("%Y-%m-%d")
    weekly_eval.to_csv(ARTIFACTS_DIR / "test_weekly_actual_vs_pred.csv", index=False)

    print(f"\nArtifacts saved to: {ARTIFACTS_DIR}")
    for p in sorted(ARTIFACTS_DIR.iterdir()):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
