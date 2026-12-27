"""Assignment-level inference, including non-buyers. Currency is INR."""

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from .build import DB, OUT
from .policy import replay, store_growth


def effect(frame, label, y, den=None):
    # Linearise each ratio at its arm mean. For ordinary means the influence is y - mean.
    point = []
    var = []
    sizes = []
    for arm in ["control", "free_delivery"]:
        x = frame[frame.arm == arm]
        numerator = x[y].astype(float)
        denom = x[den].astype(float) if den else np.ones(len(x))
        estimate = numerator.mean() / denom.mean()
        influence = (numerator - estimate * denom) / denom.mean()
        point.append(estimate)
        var.append(influence.var(ddof=1) / len(x))
        sizes.append(len(x))
    delta = point[1] - point[0]
    se = np.sqrt(sum(var))
    df = sum(var) ** 2 / sum(v**2 / (n - 1) for v, n in zip(var, sizes))
    half = stats.t.ppf(0.975, df) * se
    return {
        "metric": label,
        "n_control": sizes[0],
        "n_free": sizes[1],
        "control": point[0],
        "free": point[1],
        "difference": delta,
        "lift_pct": 100 * delta / point[0]
        if point[0] > 0 and y not in ("change", "drift")
        else np.nan,
        "low": delta - half,
        "high": delta + half,
        "p": 2 * stats.t.sf(abs(delta / se), df),
    }


def bootstrap(x, seed=20260928, reps=2000):
    # Chunk to keep memory bounded. Independent resampling within each arm.
    rng = np.random.default_rng(seed)
    diff = np.zeros(reps)
    for arm, sign in [("control", -1), ("free_delivery", 1)]:
        v = x.loc[x.arm == arm, "nights"].to_numpy(float)
        for i in range(0, reps, 40):
            k = min(reps - i, 40)
            diff[i : i + k] += sign * rng.choice(v, (k, len(v))).mean(axis=1)
    return np.quantile(diff, [0.025, 0.975])


def save(name, rows):
    pd.DataFrame(rows).to_csv(OUT / f"{name}.csv", index=False)


def run():
    with duckdb.connect(str(DB), read_only=True) as db:
        u = db.table("users").df().sort_values("customer_id").set_index("customer_id")
        fixed = (
            db.sql("SELECT city,sum(expense) AS cost FROM calendar GROUP BY city")
            .df()
            .set_index("city")
            .cost
        )
        save("city_policy", replay(u, fixed))
        save("day_stores", [store_growth(db)])
        prior = (
            db.sql(
                "SELECT customer_id,sum(gmv) AS pre_gmv,sum(cm) AS pre_cm FROM orders WHERE NOT post GROUP BY 1"
            )
            .df()
            .set_index("customer_id")
        )
        u = u.join(prior).fillna({"pre_gmv": 0, "pre_cm": 0})
        w = db.sql("""SELECT a.customer_id,t.wk,count(o.order_id) AS nights,coalesce(sum(o.variable_cm),0) AS net
        FROM assignments a CROSS JOIN range(1,9) t(wk) LEFT JOIN orders o ON a.customer_id=o.customer_id AND o.wk=t.wk AND o.night
        GROUP BY ALL""").df()
        save(
            "fees",
            db.sql(
                "SELECT arm,delivery_fee,count(*) AS orders,sum(discount) AS discount FROM orders WHERE night GROUP BY ALL ORDER BY 1,2"
            ).df(),
        )
        cohorts = db.sql("""WITH firsts AS (SELECT customer_id,min(wk) AS start_wk FROM orders WHERE night GROUP BY 1)
        SELECT start_wk,wk,count(distinct customer_id) AS active FROM firsts JOIN orders USING(customer_id)
        WHERE night GROUP BY ALL ORDER BY ALL""").df()
        cohorts["cohort"] = cohorts.start_wk.map(
            cohorts.query("wk==start_wk").set_index("wk").active
        )
        cohorts["return_pct"] = cohorts.active / cohorts.cohort * 100
        save("cohorts", cohorts)
    u["converted"] = u.nights.gt(0).astype(int) * 100
    u["total"] = u.day_n + u.nights
    u["tenure"] = (pd.Timestamp("2026-09-28") - u.signup_date).dt.days
    u["change"] = u.day_n - u.pre
    u["segment"] = pd.cut(
        u.pre, [-1, 0, 3, 7, np.inf], labels=["None", "1-3", "4-7", "8+"]
    )
    u["ever"] = u.nights.gt(0)
    u["repeat"] = u.nights.ge(2)
    specs = [
        ("Night orders / user", "nights"),
        ("Conversion (%)", "converted"),
        ("Night AOV", "basket", "nights"),
        ("Night variable CM / user", "night_var"),
        ("Night allocated CM / user", "night_cm"),
        ("Night allocated CM / order", "night_cm", "nights"),
        ("Day orders / user", "day_n"),
        ("All orders / user", "total"),
        ("All variable CM / user", "total_var"),
        ("Day change / user", "change"),
    ]
    result = [effect(u, *s) for s in specs]
    for row in result:
        row["bonferroni_p"] = min(1.0, len(result) * row["p"])
    save("effects", result)
    pre = pd.get_dummies(
        u[["pre", "pre_gmv", "pre_cm", "tenure", "city", "segment"]], dtype=float
    )
    pre["zero_pre"] = (u.pre == 0).astype(int)
    balance = []
    for col in pre:
        c, f = [pre.loc[u.arm == a, col] for a in ["control", "free_delivery"]]
        balance.append(
            {
                "feature": col,
                "p": stats.ttest_ind(f, c, equal_var=False).pvalue,
                "control": c.mean(),
                "free": f.mean(),
                "smd": (f.mean() - c.mean()) / np.sqrt((c.var() + f.var()) / 2),
            }
        )
    save("balance", balance)
    monthly = w.assign(half=np.where(w.wk <= 4, "early", "late")).pivot_table(
        index="customer_id", columns="half", values="nights", aggfunc="sum"
    )
    u["drift"] = (monthly.late - monthly.early) / 4
    novelty = effect(u, "Late vs early change per week", "drift")
    save("novelty", [novelty])
    weeks = []
    for wk, f in w.groupby("wk"):
        f = f.join(u.arm, on="customer_id")
        f["converted"] = f.nights.gt(0).astype(int) * 100
        for spec in [specs[0], specs[1], ("Night variable CM / user", "net")]:
            weeks.append(dict(wk=wk, **effect(f, *spec)))
    save("weekly", weeks)
    # Conditioning on buying is selective. Report descriptive and adjusted comparisons separately.
    for col in ["ever", "segment", "arm", "city"]:
        g = u.groupby(col, observed=True)
        frame = g.agg(
            users=("nights", "size"),
            baseline=("pre", "mean"),
            day=("day_n", "mean"),
            change=("change", "mean"),
            nights=("nights", "mean"),
            buyers=("ever", "sum"),
            repeaters=("repeat", "sum"),
        )
        frame["repeat_pct"] = 100 * frame.repeaters / frame.buyers
        save("customers_" + col, frame.reset_index())
    X = pd.get_dummies(
        u[["ever", "pre", "tenure", "city", "arm"]], drop_first=True, dtype=float
    ).astype(float)
    model = sm.OLS(u.day_n, sm.add_constant(X)).fit(cov_type="HC3")
    lo, hi = bootstrap(u)
    counts = u.arm.value_counts()
    save(
        "diagnostics",
        [
            {
                "assigned": len(u),
                "zero_post": (u.total == 0).sum(),
                "zero_night": (~u.ever).sum(),
                "srm_p": stats.chisquare(counts).pvalue,
                "max_abs_smd": max(abs(i["smd"]) for i in balance),
                "bootstrap_low": lo,
                "bootstrap_high": hi,
                "adjusted_association": model.params["ever"],
                "assoc_low": model.conf_int().loc["ever", 0],
                "assoc_high": model.conf_int().loc["ever", 1],
            }
        ],
    )
    print(pd.DataFrame(result).round(5).to_string(index=False))


if __name__ == "__main__":
    run()
