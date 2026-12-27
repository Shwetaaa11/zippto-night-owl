"""Daily, bottom-up forecasts. Each fold simulates the full deployment horizon."""

import duckdb
import numpy as np
import pandas as pd

from .build import DB, OUT


def models(y, h=28):
    m = len(y)
    # All origins follow a Sunday. Day 0 is Monday.
    train = np.arange(m)
    future = np.arange(m, m + h)

    def features(t):
        return np.column_stack([np.eye(7)[t % 7], t])

    coef = np.linalg.lstsq(features(train), y, rcond=None)[0]
    return {
        "Last day": np.repeat(y[-1], h),
        "Last week": y[future % 7 + m - 7],
        "14-day mean": np.repeat(np.mean(y[-14:]), h),
        "Weekday mean": y.reshape(-1, 7).mean(axis=0)[future % 7],
        "Weekday + trend": np.maximum(0, features(future) @ coef),
    }


def evaluate(history, origins=(14, 21, 28), h=28):
    rows = []
    for end in origins:
        for city in history:
            series = history[city]
            for model, pred in models(series.iloc[:end].to_numpy(), h).items():
                for dt, value in zip(series.index[end : end + h], pred, strict=True):
                    rows.append(
                        (series.index[end - 1], dt, city, model, series.at[dt], value)
                    )
    back = pd.DataFrame(
        rows, columns=["origin", "date", "city", "model", "actual", "prediction"]
    )
    network = (
        back.groupby(["origin", "date", "model"], as_index=False)[
            ["actual", "prediction"]
        ]
        .sum()
        .assign(city="Network")
    )
    back = pd.concat([back, network], ignore_index=True)
    back["error"] = back.actual - back.prediction
    scores = []
    for (city, model), g in back.groupby(["city", "model"]):
        scores.append(
            {
                "city": city,
                "model": model,
                "mae": g.error.abs().mean(),
                "rmse": np.sqrt((g.error**2).mean()),
                "wape": 100 * g.error.abs().sum() / g.actual.sum(),
                "radius": g.error.abs().quantile(0.9),
            }
        )
    scores = pd.DataFrame(scores).sort_values(["city", "mae"])
    best = scores.query("city=='Network'").iloc[0].model
    return back, scores, best


def run():
    with duckdb.connect(str(DB), read_only=True) as db:
        history = (
            db.sql(
                "SELECT dt,city,sum(n) AS n FROM calendar GROUP BY ALL ORDER BY dt,city"
            )
            .df()
            .pivot(index="dt", columns="city", values="n")
        )
    assert history.shape == (56, 4) and history.notna().all().all()
    back, scores, best = evaluate(history)
    check, _, _ = evaluate(history, (28, 35, 42), 14)
    sensitivity = (
        check.assign(abs_error=check.error.abs())
        .groupby(["city", "origin", "model"], as_index=False)
        .abs_error.mean()
        .rename(columns={"abs_error": "mae"})
    )
    sensitivity.to_csv(OUT / "forecast_sensitivity.csv", index=False)
    forecast = pd.DataFrame(
        {k: models(history[k].to_numpy())[best] for k in history},
        index=pd.date_range(history.index.max() + pd.Timedelta(days=1), periods=28),
    )
    for f in (history, forecast):
        f["Network"] = f.sum(axis=1)
    future = (
        forecast.rename_axis("date")
        .reset_index()
        .melt("date", var_name="city", value_name="prediction")
    )
    radius = future.city.map(scores[scores.model == best].set_index("city").radius)
    future["low"] = (future.prediction - radius).clip(lower=0)
    future["high"] = future.prediction + radius
    future["model"] = best
    history.rename_axis("date").reset_index().melt(
        "date", var_name="city", value_name="orders"
    ).to_csv(OUT / "history.csv", index=False)
    for name, df in [("forecast", future), ("backtest", back), ("scores", scores)]:
        df.to_csv(OUT / f"{name}.csv", index=False)
    print(
        scores.query("city=='Network'").round(2),
        future.groupby("city").prediction.sum(),
    )


if __name__ == "__main__":
    run()
