"""Closed registry. User text only selects a key. No generated SQL or tools."""

import re
from threading import Timer

import duckdb

from .metrics import csv, cube

SAMPLES = [
    "Which city has the worst night contribution margin?",
    "Why are night orders losing money?",
    "Compare night and day on-time delivery.",
    "What is the free-delivery experiment lift?",
    "How many orders are required to break even?",
    "Show weekly night-order growth.",
    "Which stores have low demand but high fixed costs?",
    "What is the night repeat rate?",
    "Best night contribution margin city?",
    "Are night orders making or losing money?",
    "Refund rate?",
    "AOV?",
    "Contribution margin per night order?",
]
REGISTRY = {
    "best": (
        "Night CM / order, highest first",
        "SELECT city,sum(cm)/sum(n) AS cm_per_order FROM sales WHERE night GROUP BY city ORDER BY 2 DESC",
    ),
    "city": (
        "Night CM / order, lowest first",
        "SELECT city,sum(cm)/sum(n) AS cm_per_order FROM sales WHERE night GROUP BY city ORDER BY 2",
    ),
    "loss": (
        "Night INR per order. Fixed cost bridges pre-store contribution to the final result.",
        "SELECT sum(revenue)/sum(n) AS revenue,sum(rider+pack)/sum(n) AS variable_cost,sum(variable_cm)/sum(n) AS before_store,sum(fixed)/sum(n) AS store_cost,sum(cm)/sum(n) AS margin FROM sales WHERE night",
    ),
    "time": (
        "On-time deliveries as % of timed orders",
        "SELECT IF(night,'Night','Day') AS period,100*sum(timely)/sum(timed) AS pct FROM sales GROUP BY night ORDER BY night DESC",
    ),
    "even": (
        "Average orders per eligible store-night at current mix",
        "WITH c AS (SELECT city,sum(eligible) AS dates,sum(cost) AS cost FROM capacity GROUP BY city) SELECT city,sum(n)/max(dates) AS actual,CASE WHEN sum(variable_cm)>0 THEN max(cost)*sum(n)/max(dates)/sum(variable_cm) END AS needed FROM sales JOIN c USING(city) WHERE night GROUP BY city ORDER BY 1",
    ),
    "weekly": (
        "Night orders and week-on-week change (%)",
        "WITH t AS (SELECT wk,sum(n) AS orders FROM sales WHERE night GROUP BY wk) SELECT *,100*(orders/lag(orders) OVER (ORDER BY wk)-1) AS growth_pct FROM t ORDER BY wk",
    ),
    "stores": (
        "Night volume and INR fixed per order, highest burden first",
        "SELECT city,store_id,sum(n) AS orders,sum(fixed) AS fixed,sum(fixed)/sum(n) AS fixed_per_order FROM sales WHERE night GROUP BY ALL ORDER BY 5 DESC",
    ),
}


def ask(text):
    q = text.strip().lower()
    if len(q) > 180 or re.search(
        r"[^a-z0-9 %?,.\-]|\b(select|from|update|insert|file|copy|read|delete|drop|sql|http|attach|secrets|pragma|union|ignore|password)\b",
        q,
    ):
        return "Unsupported input. Choose a listed question.", None, ""

    def normalize(s):
        return " ".join(s.casefold().rstrip("?. ").replace("-", " ").split())

    q = normalize(q)
    samples = dict(
        zip(
            map(normalize, SAMPLES[:8]),
            ["city", "loss", "time", "lift", "even", "weekly", "stores", "repeat"],
            strict=True,
        )
    )
    aliases = {
        "city": ["worst night contribution margin city", "worst night cm city"],
        "best": [
            "best night contribution margin city",
            "best night cm city",
            "which city has the best night contribution margin",
            "which city has the highest night contribution margin",
        ],
        "loss": [
            "are night orders making or losing money",
            "are night orders profitable",
            "why are night orders unprofitable",
        ],
        "time": [
            "night on time",
            "night on time rate",
            "night vs day on time",
            "on time night vs day",
        ],
        "lift": ["experiment lift", "free delivery lift", "night order lift"],
        "repeat": ["night repeat rate"],
        "aov": [
            "aov",
            "average order value",
            "night aov",
            "day aov",
            "night vs day aov",
        ],
        "refund": [
            "refund rate",
            "night refund rate",
            "day refund rate",
            "night vs day refund rate",
        ],
        "unit": [
            "contribution margin per night order",
            "night cm per order",
            "night contribution margin per order",
            "contribution margin per order",
        ],
        "even": ["night break even", "break even orders"],
        "weekly": ["weekly night orders", "weekly night order growth"],
    }
    phrases = {v: k for k, values in aliases.items() for v in values}
    k = samples.get(q) or phrases.get(
        re.sub(r"^(?:what is (?:the )?|show (?:me )?(?:the )?)", "", q)
    )
    if not k:
        return (
            "Unsupported question or filter. Choose a listed question for the full launch network.",
            None,
            "",
        )
    numbers = {"lift": 12, "repeat": 8, "aov": 4, "refund": 9, "unit": 6}
    if k in numbers:
        row = csv("answers").set_index("number").loc[numbers[k]]
        return row.answer + " · " + row.unit, None, row.sql
    title, sql = REGISTRY[k]
    sql += " LIMIT 30"
    with duckdb.connect(config={"enable_external_access": False, "threads": 1}) as db:
        db.register(
            "sales",
            cube()[
                [
                    "city",
                    "store_id",
                    "wk",
                    "night",
                    "cm",
                    "n",
                    "revenue",
                    "pack",
                    "rider",
                    "fixed",
                    "variable_cm",
                    "timely",
                    "timed",
                ]
            ],
        )
        db.register("capacity", csv("capacity")[["city", "eligible", "cost"]])
        timer = Timer(4, db.interrupt)
        timer.start()
        try:
            result = db.execute(sql).df()
        finally:
            timer.cancel()
    if k == "loss":
        margin = result.margin.iloc[0]
        title = f"Night orders {'lose' if margin < 0 else 'earn'} INR {abs(margin):,.2f} per delivery after store costs."
    return title, result, sql
