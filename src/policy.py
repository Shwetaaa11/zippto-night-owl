"""City-standardised policy replays and observational store-level comparison."""

import numpy as np
import pandas as pd
from scipy import stats


def replay(u, fixed, reps=4000, seed=20260928):
    rng = np.random.default_rng(seed)
    rows = []
    simulations = {}
    assert set(u.city) == set(fixed.index)
    for city, g in u.sort_index().groupby("city"):
        cost = float(fixed[city])
        r = {
            "city": city,
            "assigned": len(g),
            "cost": cost,
            "observed": g.night_var.sum() - cost,
        }
        for arm, key in [("control", "paid"), ("free_delivery", "free")]:
            sub = g[g.arm == arm]
            r[key + "_orders"] = sub.nights.mean() * len(g)
            r[key] = sub.night_var.mean() * len(g) - cost
            if key == "paid":
                v = sub.night_var.to_numpy(float)
                simulations[city] = np.concatenate(
                    [
                        rng.choice(v, (min(40, reps - i), len(v))).mean(axis=1) * len(g)
                        - cost
                        for i in range(0, reps, 40)
                    ]
                )
        rows.append(r)
    out = pd.DataFrame(rows).set_index("city").sort_values("paid", ascending=False)
    out.loc["Network"] = out.sum()
    simulations["Network"] = sum(simulations.values())
    out["saving"] = out.paid - out.observed
    out["paid_unit"] = out.paid / out.paid_orders
    for q, name in [(0.025, "paid_low"), (0.975, "paid_high")]:
        out[name] = [np.quantile(simulations[city], q) for city in out.index]
    return out.reset_index()


def store_growth(db):
    frame = db.sql("""SELECT store_id, night_enabled,
        count(order_id) FILTER (WHERE NOT post) AS baseline,
        count(order_id) FILTER (WHERE post) AS later
        FROM stores LEFT JOIN orders USING (store_id) WHERE NOT night
        GROUP BY ALL ORDER BY store_id""").df()
    assert (
        frame.baseline.min() > 0
        and len(frame) == db.sql("select count(*) from stores").fetchone()[0]
    )
    change = 100 * (frame.later / frame.baseline - 1)
    yes, no = change[frame.night_enabled], change[~frame.night_enabled]
    test = stats.ttest_ind(yes, no, equal_var=False)
    lo, hi = test.confidence_interval()
    return {
        "enabled_n": len(yes),
        "others_n": len(no),
        "enabled_pct": yes.mean(),
        "others_pct": no.mean(),
        "gap_pp": yes.mean() - no.mean(),
        "low": lo,
        "high": hi,
        "p": test.pvalue,
    }
