"""Build the local database and aggregate public artifacts from v1.1."""

import json
from pathlib import Path

import duckdb
import pandas as pd

from .ingestion import RAW
from .validation import OUT, answers

DB = Path("data/processed/night.duckdb")


def audit(db):
    def one(q):
        return db.sql(q).fetchone()[0]

    def count(table, where="true"):
        return one(f"SELECT count(*) FROM {table} WHERE {where}")

    for t, key in [
        ("customers", "customer_id"),
        ("assignments", "customer_id"),
        ("riders", "rider_id"),
        ("stores", "store_id"),
        ("rates", "hour"),
        ("orders", "order_id"),
    ]:
        assert count(t) == one(f"SELECT count(distinct {key}) FROM {t}"), t
    n = count("raw")
    exact = n - one(
        "SELECT count(*) FROM (SELECT DISTINCT * EXCLUDE(line_no) FROM raw)"
    )
    issues = []

    def log(issue, logic, num, fix, reason, effect, before=n, drop=False):
        issues.append(
            {
                "issue": issue,
                "detection": logic,
                "affected": num,
                "before": before,
                "after": before - num if drop else before,
                "action": fix,
                "reason": reason,
                "effect": effect,
                "status": "PASS",
            }
        )

    log(
        "UTC stamps",
        "Z suffix",
        count("raw", "ends_with(created_at,'Z')"),
        "Convert once",
        "Local clock",
        "Changes date/hour",
    )
    log(
        "City spellings",
        "Raw city differs from store",
        count("raw JOIN stores using(store_id)", "raw.city<>stores.city"),
        "Use store city",
        "One verified geography",
        "Regroups GMV",
    )
    log(
        "Exact copies",
        "All fields identical",
        exact,
        "Remove repeats",
        "Repeated events",
        "Prevents duplicate sales",
        n,
        True,
    )
    unique = count("events")
    log(
        "Other repeated IDs",
        "Same ID after exact copies",
        n - exact - unique,
        "Keep earliest line after agreement check",
        "Representational changes only",
        "Avoid inflated amounts",
        n - exact,
        True,
    )
    before = unique
    for issue, where, why in [
        ("Test events", "is_test", "QA traffic"),
        ("Cancelled", "status='CANCELLED' and not is_test", "No delivery"),
        (
            "Refund records",
            "status='REFUNDED' and not is_test",
            "Value linked to original",
        ),
    ]:
        num = count("events", where)
        log(
            issue,
            where,
            num,
            "Separate",
            why,
            "Excluded from order counts",
            before,
            True,
        )
        before -= num
    assert before == count("orders")
    checks = {
        "Conflicting canonical IDs": "SELECT count(*)-(SELECT count(*) FROM events) FROM (SELECT DISTINCT * EXCLUDE(line_no) FROM normalized)",
        "Bad timestamps or city": "SELECT count(*) FROM normalized WHERE ist IS NULL OR city IS NULL",
        "Unknown stamp convention": "SELECT count(*) FROM raw WHERE source_system IS NULL OR source_system NOT IN ('app','legacy_pos') OR ends_with(created_at,'Z')<>(source_system='legacy_pos')",
        "Missing fields or unknown status": "SELECT count(*) FROM events WHERE status IS NULL OR is_test IS NULL OR status NOT IN ('DELIVERED','CANCELLED','REFUNDED') OR order_id IS NULL OR gmv IS NULL OR discount IS NULL OR delivery_fee IS NULL",
        "Non-test orphans or geography mismatch": """SELECT count(*) FROM events e LEFT JOIN riders r USING(rider_id)
    LEFT JOIN customers c USING(customer_id) WHERE NOT is_test AND (e.city IS DISTINCT FROM r.city OR e.city IS DISTINCT FROM c.city)""",
        "Refund linkage": "SELECT count(*) FROM events r LEFT JOIN orders o ON regexp_replace(r.order_id,'-R$','')=o.order_id WHERE r.status='REFUNDED' AND (o.order_id IS NULL OR o.customer_id<>r.customer_id OR o.store_id<>r.store_id OR r.gmv>=0 OR NOT ends_with(r.order_id,'-R'))",
        "Amounts": "SELECT count(*) FROM orders WHERE gmv<=0 OR refunded>gmv OR discount<0 OR discount>gmv OR delivery_fee<0 OR rider IS NULL",
        "Missing or implausible duration": "SELECT count(*) FROM orders WHERE on_time IS NULL OR promised_minutes<=0 OR delivered_minutes<=0 OR delivered_minutes>1440",
        "Assignment coverage": "SELECT count(*) FROM customers FULL JOIN assignments USING(customer_id) WHERE city IS NULL OR experiment_group IS NULL OR experiment_group NOT IN ('control','free_delivery') OR assigned_at IS DISTINCT FROM DATE '2026-09-28'",
        "Outside service window": "SELECT count(*) FROM orders JOIN stores USING(store_id) WHERE (night AND (NOT post OR NOT night_enabled)) OR dt NOT BETWEEN '2026-08-03' AND '2026-11-22'",
        "Missing rider hours": "SELECT 24-count(*) FROM rates WHERE hour BETWEEN 0 AND 23",
        "Missing store dates": "SELECT (SELECT count(*) FROM stores WHERE night_enabled)*56-count(*) FROM calendar",
        "Night fee crossover": "SELECT count(*) FROM orders WHERE night AND delivery_fee<>CASE WHEN arm='control' THEN 25 ELSE 0 END",
    }
    population = {
        "Missing fields or unknown status": unique,
        "Non-test orphans or geography mismatch": count("events", "NOT is_test"),
        "Refund linkage": count("events", "status='REFUNDED'"),
        "Amounts": before,
        "Missing or implausible duration": before,
        "Assignment coverage": count("customers"),
        "Outside service window": before,
        "Missing rider hours": 24,
        "Missing store dates": count("calendar"),
        "Night fee crossover": count("orders", "night"),
    }
    for name, q in checks.items():
        bad = one(q)
        assert bad == 0, (name, bad)
        log(
            name,
            q,
            bad,
            "Fail build if present",
            "Integrity check",
            "No changes",
            population.get(name, n),
        )
    assert (
        abs(one("SELECT sum(fixed)-(SELECT sum(expense) FROM calendar) FROM pnl"))
        < 1e-5
    )
    db.sql("""WITH a AS (SELECT r.order_id,ends_with(r.created_at,'Z') AS utc,r.city<>s.city AS alias_flag,
    row_number() OVER(PARTITION BY order_id ORDER BY line_no)>1 AS extra,r.is_test,r.status FROM raw r JOIN stores s USING(store_id))
    SELECT count(*) FILTER(utc OR alias_flag OR extra OR is_test OR status<>'DELIVERED') AS any_flag_rows,
    count(DISTINCT order_id) FILTER(utc OR alias_flag OR extra OR is_test OR status<>'DELIVERED') AS unique_flagged_ids,
    count(*) FILTER(utc AND alias_flag) AS both_city_and_utc FROM a""").df().to_csv(
        OUT / "overlap.csv", index=False
    )
    db.sql("""SELECT night,promised_minutes,count(*) AS n, avg(delivered_minutes) AS mean_minutes,
    100*avg((delivered_minutes<=10)::INT) AS within_ten_pct FROM orders WHERE post GROUP BY ALL ORDER BY ALL""").df().to_csv(
        OUT / "promises.csv", index=False
    )
    db.sql(
        """SELECT promo_code,night,count(*) AS orders,sum(discount) AS discount FROM orders WHERE post GROUP BY ALL ORDER BY ALL"""
    ).df().to_csv(OUT / "promos.csv", index=False)
    pd.DataFrame(issues).to_csv(OUT / "audit.csv", index=False)
    db.sql(
        """SELECT r.city AS raw_city,s.city AS store_city,count(*) AS records FROM raw r JOIN stores s USING(store_id) GROUP BY ALL ORDER BY 2,1"""
    ).df().to_csv(OUT / "aliases.csv", index=False)
    db.sql("""SELECT r.created_at,n.ist,r.city AS original,n.city AS canonical FROM raw r JOIN normalized n USING(line_no)
    WHERE r.city<>n.city AND ends_with(r.created_at,'Z') AND left(r.created_at,10)<>left(cast(n.ist as varchar),10) ORDER BY line_no LIMIT 3""").df().to_csv(
        "data/processed/examples.csv", index=False
    )
    inventory = []
    for f in sorted(RAW.iterdir(), key=lambda p: p.name.casefold()):
        info = {"file": f.name, "bytes": f.stat().st_size}
        if f.suffix == ".csv":
            tbl = {
                "orders": "raw",
                "cost_rider_by_hour": "rates",
                "experiment_assignment": "assignments",
            }.get(f.stem, f.stem)
            info.update(
                rows=count(tbl),
                fields={
                    col: {"type": str(typ), "missing": count(tbl, col + " IS NULL")}
                    for col, typ in zip(db.table(tbl).columns, db.table(tbl).types)
                    if col != "line_no"
                },
            )
        inventory.append(info)
    (OUT / "inventory.json").write_bytes(
        (json.dumps(inventory, indent=2) + "\n").encode("utf8")
    )
    print(
        db.sql(
            "SELECT * FROM (SELECT night,count(*),sum(gmv),sum(refunded),sum(cm),avg(refund_adjusted_cm) FROM orders WHERE post GROUP BY night)"
        ).fetchall()
    )


BANDS = """CASE WHEN hr<2 THEN '00-02' WHEN hr<4 THEN '02-04' WHEN hr<10 THEN '04-10'
 WHEN hr<16 THEN '10-16' WHEN hr<22 THEN '16-22' ELSE '22-24' END"""


def export(db):
    measures = [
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
    sums = ",".join(f"sum({k})::DOUBLE AS {k}" for k in measures)
    db.execute(f"""COPY (SELECT city,store_id,{BANDS} AS band,night,wk,arm,{sums}
      FROM pnl GROUP BY ALL ORDER BY 1,2,3,5,6) TO 'outputs/cube.parquet' (FORMAT PARQUET)""")
    db.execute(f"""COPY (SELECT city,store_id,hr,{BANDS} AS band,night,{sums}
      FROM pnl GROUP BY ALL ORDER BY 1,2,3) TO 'outputs/hourly.csv' (HEADER)""")
    # Distinct customers are not additive. Materialise supported rollups before removing IDs.
    from itertools import product

    db.execute(
        f"CREATE TEMP TABLE base AS SELECT customer_id,city,store_id,wk,arm,{BANDS} AS band,night FROM orders WHERE post"
    )
    db.execute(
        "CREATE TEMP TABLE scope AS SELECT * EXCLUDE(customer_id), 0::BIGINT AS buyers, 0::BIGINT AS repeaters FROM base LIMIT 0"
    )
    # Compute one grouping at a time. A single 36-way grouping set exceeded 1 GB.
    for loc, week, group, time in product(
        [[], ["city"], ["city", "store_id"]],
        [[], ["wk"]],
        [[], ["arm"]],
        [[], ["night"], ["night", "band"]],
    ):
        keys = loc + week + group + time
        fields = ",".join(
            [
                k if k in keys else "NULL AS " + k
                for k in ["city", "store_id", "wk", "arm", "band", "night"]
            ]
        )
        db.execute(f"""INSERT INTO scope SELECT {fields},count(*),count(*) FILTER (n>=2)
            FROM (SELECT customer_id,{fields},count(*) AS n FROM base GROUP BY ALL) GROUP BY ALL""")
    db.execute(
        "COPY (FROM scope ORDER BY ALL) TO 'outputs/buyers.parquet' (FORMAT PARQUET)"
    )
    for name, q in {
        "capacity": "SELECT city, store_id,wk, count(*) AS eligible,sum(n) AS orders,sum((n=0)::int) AS empty,sum(expense) AS cost FROM (SELECT *,1+floor(date_diff('day',DATE '2026-09-28',dt)/7)::int AS wk FROM calendar) GROUP BY ALL ORDER BY ALL",
        "cities": f"SELECT city,{sums},sum(cm)/sum(n) AS unit_cm, sum(variable_cm)/sum(n) AS unit_var, sum(cm)/sum(revenue)*100 AS cm_pct FROM pnl WHERE night GROUP BY city ORDER BY unit_cm",
        "periods": f"SELECT night,{sums} FROM pnl GROUP BY night ORDER BY night DESC",
        "quality": "SELECT status,is_test,count(*) AS records,count(distinct order_id) AS ids FROM raw GROUP BY ALL ORDER BY ALL",
    }.items():
        db.sql(q).df().round(8).to_csv(OUT / f"{name}.csv", index=False)
    db.execute("COPY orders TO 'data/processed/orders.parquet' (FORMAT PARQUET)")


def build():
    OUT.mkdir(exist_ok=True)
    DB.parent.mkdir(exist_ok=True, parents=True)
    tmp = DB.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    with duckdb.connect(str(tmp)) as db:
        db.execute("SET threads=3;SET memory_limit='1GB'")
        for name in ["cleaning", "economics"]:
            db.execute(Path(f"sql/{name}.sql").read_text())
        audit(db)
        answers(db)
        export(db)
    tmp.replace(DB)


if __name__ == "__main__":
    build()
