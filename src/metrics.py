"""Aggregate only additive measures. Distinct buyer counts use a separate lookup."""

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("outputs")


def csv(name):
    return pd.read_csv(OUT / (name + ".csv"))


def cube():
    return pd.read_parquet(OUT / "cube.parquet")


def scope(data, filters):
    for k, v in filters.items():
        if v is not None:
            data = data[data[k] == v]
    return data


def repeat(buyers, filters):
    b = buyers
    for k, v in filters.items():
        b = b[b[k].isna() if v is None else b[k] == v]
    if b.empty:
        return np.nan
    assert len(b) == 1
    return 100 * b.repeaters.iloc[0] / b.buyers.iloc[0]


def summarize(x, keys):
    cols = [
        "n",
        "gmv",
        "refunded",
        "discount",
        "delivery_fee",
        "revenue",
        "rider",
        "pack",
        "variable_cm",
        "fixed",
        "cm",
        "timely",
        "timed",
        "idle",
    ]
    s = x.groupby(keys, as_index=False)[cols].sum()
    n = s.n.replace(0, np.nan)
    s["net_gmv"] = s.gmv - s.refunded
    s["aov"] = s.gmv / n
    s["unit_cm"] = s.cm / n
    s["cm_pct"] = 100 * s.cm / s.revenue.replace(0, np.nan)
    s["on_time_pct"] = 100 * s.timely / s.timed.replace(0, np.nan)
    s["refund_pct"] = 100 * s.refunded / s.gmv.replace(0, np.nan)
    s["before_fixed"] = s.variable_cm / n
    return s


def scenario(df, volume=0, rider=0, fee=0, discount=0):
    # Whole-city calendar only. The unchanged cost base must not scale with volume.
    z = df.copy()
    z["per_order"] = z.variable_cm / z.n - rider + fee - 0.22 * discount
    z["required"] = z.fixed / z.n
    z["actual_per_night"] = z.n / z.eligible
    z["break_even"] = (z.cost / z.eligible) / z.per_order.where(z.per_order > 0)
    z["projected_cm"] = z.n * (1 + volume / 100) * z.per_order - z.cost
    return z


def capacity(key="city", data=None):
    x = cube() if data is None else data
    s = summarize(x[x.night], key)
    return s.merge(
        csv("capacity")
        .groupby(key, as_index=False)[["eligible", "empty", "cost"]]
        .sum(),
        on=key,
    )
