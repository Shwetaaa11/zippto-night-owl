"""Second implementation. Checks start from CSV, never from the analysis database."""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .ingestion import RAW

OUT = Path("outputs")


def read(name):
    return pd.read_csv(RAW / f"{name}.csv")


def local(s):
    z = s.str.endswith("Z")
    naive = pd.to_datetime(
        s.str.replace("T", " ").str.rstrip("Z"), format="%Y-%m-%d %H:%M:%S"
    )
    return naive + pd.to_timedelta(z.astype(int) * 330, unit="m")


def reference():
    raw = read("orders")
    utc = raw.source_system.eq("legacy_pos")
    assert utc.equals(raw.created_at.str.endswith("Z"))
    x = raw.drop_duplicates("order_id").copy()
    r = x.loc[x.status.eq("REFUNDED") & ~x.is_test]
    refunds = (-r.gmv).groupby(r.order_id.str.removesuffix("-R")).sum()
    d = x.loc[x.status.eq("DELIVERED") & ~x.is_test].copy()
    d["ref"] = d.order_id.map(refunds).fillna(0)
    assert np.isclose(d.ref.sum(), -r.gmv.sum())
    d["t"] = local(d.created_at)
    p = d.loc[d.t >= pd.Timestamp("2026-09-28")].copy()
    p["hr"] = p.t.dt.hour
    p["city"] = p.store_id.map(read("stores").set_index("store_id").city)
    p["net"] = p.gmv - p.ref
    rates = read("cost_rider_by_hour").set_index("hour").rider_cost_per_order
    k = json.loads((RAW / "cost_sheet.json").read_text())
    p["var"] = (
        (p.gmv - p.discount) * k["gross_margin_on_goods"]
        + p.delivery_fee
        - p.hr.map(rates)
        - k["packaging_cost_per_order"]
    )
    enabled = read("stores").query("night_enabled").groupby("city").size()
    fixed = (
        enabled
        * p.t.dt.normalize().nunique()
        * k["night_store_cost_per_store_per_night_inr"]
    )
    n = p[p.hr.between(0, 3)]
    day = p[p.hr >= 4]
    city = (n.groupby("city")["var"].sum() - fixed) / n.city.value_counts()
    assigned = read("experiment_assignment").set_index("customer_id").experiment_group
    rates = n.customer_id.map(assigned).value_counts() / assigned.value_counts()

    def pair(fn):
        return [(True, fn(n)), (False, fn(day))]

    return [
        [(len(d),)],
        list(p.groupby("city").net.sum().sort_values(ascending=False).items()),
        [(100 * len(n) / len(p),)],
        pair(lambda s: s.gmv.sum() / len(s)),
        pair(
            lambda s: (
                100
                * (s.delivered_minutes <= s.promised_minutes).sum()
                / s.delivered_minutes.count()
            )
        ),
        [(True, (n["var"].sum() - fixed.sum()) / len(n)), (False, day["var"].mean())],
        [(city.idxmin(), city.min())],
        [(100 * n.customer_id.value_counts().gt(1).mean(),)],
        pair(lambda s: 100 * s.ref.sum() / s.gmv.sum()),
        [(raw.order_id.duplicated().sum(),)],
        [(utc.sum(),)],
        [
            (
                rates.free_delivery,
                rates.control,
                100 * (rates.free_delivery - rates.control) / rates.control,
            )
        ],
    ]


def fmt(i, rows):
    if i in (1, 10, 11):
        return f"{rows[0][0]:,}"
    if i == 12:
        f, c, l = rows[0]
        return f"Free {f:.6f} / Control {c:.6f} / Lift {l:+.3f}%"
    if i in (3, 8):
        return f"{rows[0][0]:.3f}%"
    return " / ".join(
        f"{('Night' if k else 'Day') if isinstance(k, bool) else k} {v:,.3f}%"
        if i in (5, 9)
        else f"{('Night' if k else 'Day') if isinstance(k, bool) else k} {v:,.2f}"
        for k, v in rows
    )


defs = [
    "Unique non-test DELIVERED IDs",
    "Sum of gross less linked refunds, descending",
    "100 × night orders / deliveries",
    "Gross GMV / deliveries",
    "100 × on time (including equality) / timed deliveries",
    "(Goods margin + fees - rider - pack - calendar expense) / deliveries",
    "Lowest city night CM / night deliveries",
    "100 × repeat night buyers / night buyers",
    "100 × linked refund value / gross GMV",
    "All extra event IDs before exclusions",
    "All Z stamps before deduplication",
    "Night deliveries / assigned customers, lift vs control",
]


def answers(db):
    expected = reference()
    extra = db.sql(
        "SELECT count(*)-count(distinct order_id) FROM raw WHERE status='DELIVERED' AND NOT is_test"
    ).fetchone()[0]
    alt = db.sql(
        "SELECT (sum(cm)-0.22*sum(refunded))/sum(n),(sum(cm)-sum(refunded))/sum(n) FROM pnl GROUP BY night ORDER BY night DESC"
    ).fetchall()
    sensitivity = f"Night / day with 22% refund reversal {alt[0][0]:.2f} / {alt[1][0]:.2f}. Full reversal {alt[0][1]:.2f} / {alt[1][1]:.2f}."
    questions = re.findall(
        r"^\d+\. (.+)$", (RAW / "questions.md").read_text(encoding="utf8"), re.MULTILINE
    )
    assert len(questions) == 12
    res = []
    for i, check in enumerate(expected, 1):
        sql = Path(f"sql/questions/q{i:02}.sql").read_text().strip()
        rows = db.execute(sql).fetchall()
        assert len(rows) == len(check), i
        for a, b in zip(rows, check, strict=True):
            for x, y in zip(a, b, strict=True):
                assert (
                    x == y
                    if isinstance(x, (bool, str, int))
                    else np.isclose(float(x), y, atol=1e-7, rtol=1e-10)
                ), (i, x, y)
        label = fmt(i, rows)
        explanation = [
            "Base for both periods.",
            f"{rows[0][0]} leads by net value.",
            "Share of delivered volume, not of customers.",
            "Gross baskets before discounts.",
            "Promise length may differ by order.",
            sensitivity,
            f"{rows[0][0]} has the lowest unit result.",
            "Conditional on ever buying at night.",
            "Value loss, not refund incidence.",
            f"All excess rows including tests, cancellations and refunds. Delivered non-test only would remove {extra:,}.",
            "Raw ingestion count including repeats.",
            "Assignment effect on frequency, including zeros.",
        ][i - 1]
        res.append(
            {
                "number": i,
                "question": questions[i - 1],
                "answer": label,
                "unit": [
                    "orders",
                    "INR",
                    "%",
                    "INR/order",
                    "%",
                    "INR/order",
                    "INR/order",
                    "%",
                    "%",
                    "rows",
                    "rows",
                    "orders/user and %",
                ][i - 1],
                "window": "03 Aug - 22 Nov 2026 IST"
                if i == 1
                else "Raw file"
                if i in (10, 11)
                else "28 Sep - 22 Nov 2026 IST",
                "definition": defs[i - 1],
                "sql": sql,
                "python": fmt(i, check),
                "interpretation": explanation,
                "status": "PASS",
            }
        )
    df = pd.DataFrame(res)
    df.to_csv(OUT / "answers.csv", index=False)
    df.to_json(OUT / "answers.json", orient="records", indent=2, force_ascii=False)
    (OUT / "answers.md").write_text(
        "# Verified answers | Zippto v1.1\n\nStep 0. Run [cleaning](../sql/cleaning.sql) then [economics](../sql/economics.sql) in one DuckDB session from the project root. The orders table contains cleaned deliveries.\n"
        + "".join(
            f"\n## {q.number}. {q.question}\n\n**{q.answer}** ({q.unit}) · {q.window}\n\n{q.definition}. {q.interpretation}\n\nPython {q.python} · {q.status}\n\n```sql\n{q.sql}\n```\n"
            for q in df.itertuples()
        ),
        encoding="utf8",
    )
    print(df[["number", "answer"]].to_string(index=False))
