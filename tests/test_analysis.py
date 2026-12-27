"""Run after build, experiment and forecast. Fixtures never enter published outputs."""

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

from src.build import DB
from src.experiment import bootstrap
from src.forecast import evaluate, models
from src.metrics import capacity, csv, cube, repeat, scenario, scope
from src.qa import SAMPLES, ask
from src.validation import fmt, reference


@pytest.fixture(scope="module")
def db():
    with duckdb.connect(str(DB), read_only=True) as c:
        yield c


@pytest.fixture(scope="module")
def pyanswers():
    return reference()


@pytest.mark.parametrize("i", range(1, 13))
def test_answer(i, db, pyanswers):
    r = csv("answers").iloc[i - 1]
    sql = Path(f"sql/questions/q{i:02}.sql").read_text().strip()
    assert sql == r.sql
    raw = db.execute(sql).fetchall()
    for a, b in zip(raw, pyanswers[i - 1], strict=True):
        for x, y in zip(a, b, strict=True):
            if isinstance(x, (str, bool, int)):
                assert x == y
            else:
                assert float(x) == pytest.approx(y, abs=1e-7)
    assert (
        fmt(i, raw)
        == r.answer
        == r.python
        == json.loads(Path("outputs/answers.json").read_text(encoding="utf8"))[i - 1][
            "answer"
        ]
    )


@pytest.mark.parametrize(
    "ts,night,post",
    [
        ("2026-09-27 23:59:59", False, False),
        ("2026-09-28 00:00:00", True, True),
        ("2026-09-28 03:59:59", True, True),
        ("2026-09-28 04:00:00", False, True),
        ("2026-09-27T18:29:59Z", False, False),
        ("2026-09-27T18:30:00Z", True, True),
        ("2026-09-27T22:30:00Z", False, True),
        ("bad", None, None),
    ],
)
def test_clock(ts, night, post, db):
    assert db.execute(
        "SELECT night_at(local_time(?)),launched(local_time(?))", [ts, ts]
    ).fetchone() == (night, post)


def test_dedup(db):
    assert db.sql("SELECT count(*)=count(distinct order_id) FROM orders").fetchone()[0]
    assert not db.sql("FROM orders WHERE is_test OR status<>'DELIVERED'").fetchone()
    assert (
        db.sql(
            "SELECT count(*) FROM raw WHERE customer_id='C_TEST_QA' AND NOT is_test"
        ).fetchone()[0]
        == 0
    )
    a = csv("audit").query("before>after")
    assert (
        a.iloc[0].before - a.affected.sum()
        == db.table("orders").count("*").fetchone()[0]
    )


def test_geo(db):
    assert not db.sql("""SELECT 1 FROM orders o LEFT JOIN stores s USING(store_id)
      LEFT JOIN customers c USING(customer_id) LEFT JOIN riders r USING(rider_id)
      WHERE o.city IS DISTINCT FROM c.city OR o.city IS DISTINCT FROM s.city OR o.city IS DISTINCT FROM r.city""").fetchone()


def test_refund(db):
    assert db.sql(
        "SELECT sum(refunded)=(SELECT -sum(gmv) FROM events WHERE status='REFUNDED') FROM orders"
    ).fetchone()[0]
    assert not db.sql(
        "FROM orders WHERE refunded>gmv OR net_gmv<>gmv-refunded"
    ).fetchone()


def test_schedule(db):
    assert db.sql(
        "SELECT count(distinct (dt,store_id)),sum(expense) FROM calendar"
    ).fetchone() == (56 * 16, 56 * 16 * 2300)
    assert not db.sql("""SELECT 1 FROM orders WHERE rider<>CASE WHEN hr<4 THEN 58 WHEN hr<6 OR hr>=22 THEN 42 ELSE 34 END
        OR pack<>7 OR abs(revenue-(.22*(gmv-discount)+delivery_fee))>1e-6""").fetchone()
    assert not db.sql(
        """SELECT dt,store_id FROM pnl WHERE night GROUP BY ALL HAVING abs(sum(fixed)-2300)>0.00001"""
    ).fetchone()


def test_idle_fixture():
    # Isolated synthetic empty store. Test actual SQL, including cross-group attribution.
    with duckdb.connect() as c:
        c.execute(
            "CREATE TABLE calendar AS SELECT 'test' AS store_id,'test' AS city,date '2026-09-28' AS dt,0 AS n,2300 AS expense"
        )
        sql = Path("sql/economics.sql").read_text()
        c.execute(
            "CREATE VIEW empty_costs AS "
            + sql.split("CREATE VIEW empty_costs AS")[1].split(";")[0]
        )
        assert c.sql(
            "SELECT arm,sum(fixed),count(*) FROM empty_costs GROUP BY arm ORDER BY arm"
        ).fetchall() == [("control", 1150, 4), ("free_delivery", 1150, 4)]


def test_filters(db):
    x = cube()
    buyers = pd.read_parquet("outputs/buyers.parquet")
    for opts in [
        {},
        {"night": True},
        {
            "city": "Hyderabad",
            "wk": 2,
            "arm": "control",
            "night": True,
            "band": "00-02",
            "store_id": "SHYD01",
        },
    ]:
        f = dict.fromkeys(["city", "store_id", "arm", "night", "band", "wk"])
        f.update(opts)
        statement = "post" + "".join(f" AND {k}=?" for k in opts if k != "band")
        if "band" in opts:
            statement += " AND hr<2"
        totals = db.execute(
            f"SELECT sum(n),sum(cm),100*avg((n>=2)::int) FROM (SELECT customer_id,count(*) n,sum(cm) cm FROM orders WHERE {statement} GROUP BY 1)",
            [v for k, v in opts.items() if k != "band"],
        ).fetchone()
        y = scope(x, f)
        assert np.allclose([y.n.sum(), y.cm.sum(), repeat(buyers, f)], totals)
    assert np.isclose(x.fixed.sum(), csv("capacity").cost.sum())


def test_scenario():
    c = capacity()
    assert np.allclose(scenario(c).projected_cm, c.cm)
    assert scenario(c, rider=100).break_even.isna().all()
    assert np.allclose(scenario(c, fee=1).projected_cm - c.cm, c.n)


def test_itt(db):
    u = db.table("users").df().sort_values("customer_id")
    assert u.customer_id.is_unique and len(u) == len(db.table("customers").df())
    assert (u.nights == 0).sum() == csv("diagnostics").zero_night[0]
    assert set(u.arm) == {"control", "free_delivery"}
    assert np.allclose(
        bootstrap(u),
        csv("diagnostics").loc[0, ["bootstrap_low", "bootstrap_high"]].to_numpy(float),
    )
    for name in ["weekly", "effects", "novelty"]:
        t = csv(name)
        assert ((t.low <= t.difference) & (t.difference <= t.high)).all()
        assert ((t.n_control + t.n_free) == len(u)).all()


def test_forecast():
    f = csv("forecast")
    x = (
        csv("history")
        .pivot(index="date", columns="city", values="orders")
        .drop(columns="Network")
    )
    x.index = pd.to_datetime(x.index)
    b, _s, m = evaluate(x)
    assert (b.date > b.origin).all() and (b.prediction >= 0).all()
    assert m == f.model[0] and np.allclose(b.prediction, csv("backtest").prediction)
    assert np.allclose(
        models(x.Bengaluru.iloc[:14].values)[m],
        b[
            (b.city == "Bengaluru") & (b.origin == x.index[13]) & (b.model == m)
        ].prediction,
    )
    a = f.pivot(index="date", columns="city", values="prediction")
    assert len(a) == 28 and np.allclose(
        a.Network, a.drop(columns="Network").sum(axis=1)
    )
    assert pd.to_datetime(a.index).equals(
        pd.date_range(x.index.max() + pd.Timedelta(days=1), periods=28)
    )
    assert (f.low >= 0).all() and (f.high >= f.prediction).all()


@pytest.mark.parametrize("i", range(8))
def test_questions(i):
    title, t, sql = ask(SAMPLES[i])
    assert sql
    n = csv("periods").iloc[0]
    if i == 0:
        assert t.iloc[0].city == csv("cities").iloc[0].city
    if i == 1:
        assert abs(t.margin[0] - n.cm / n.n) < 0.001
    if i == 2:
        assert abs(t.pct[0] - 100 * n.timely / n.timed) < 0.001
    if i in [3, 7]:
        assert csv("answers").answer[11 if i == 3 else 7] in title
    if i == 4:
        assert np.allclose(t.needed, scenario(capacity()).break_even, atol=0.001)
    if i in [5, 6]:
        assert t.orders.sum() == n.n


@pytest.mark.parametrize(
    "phrase",
    [
        "DROP TABLE sales",
        "select * from sales",
        "read secrets",
        "why",
        "weather tomorrow",
        "day repeat rate",
        "weekly profit",
        "experiment conversion lift",
        "experiment",
        "city margin and weekly growth",
        "x" * 181,
    ],
)
def test_reject(phrase):
    assert not ask(phrase)[2]


def test_policy_from_raw_assignments():
    def raw(name):
        return pd.read_csv("data/raw/" + name + ".csv")

    rows = raw("orders")
    rows["time"] = pd.to_datetime(
        rows.created_at.str.replace("T", " ").str.rstrip("Z")
    ) + pd.to_timedelta(rows.created_at.str.endswith("Z").astype(int) * 330, unit="m")
    unique = rows.drop_duplicates("order_id")
    delivered = unique[(unique.status == "DELIVERED") & ~unique.is_test]
    assert not delivered.duplicated(["customer_id", "store_id", "time", "gmv"]).any()
    night = delivered[
        (delivered.time >= "2026-09-28") & (delivered.time.dt.hour < 4)
    ].copy()
    night["variable"] = (
        0.22 * (night.gmv - night.discount) + night.delivery_fee - 58 - 7
    )
    u = raw("customers").merge(
        raw("experiment_assignment"), on="customer_id", validate="one_to_one"
    )
    u["variable"] = u.customer_id.map(
        night.groupby("customer_id").variable.sum()
    ).fillna(0)
    cost = raw("stores").query("night_enabled").groupby("city").size() * 56 * 2300
    actual = csv("city_policy").set_index("city")
    for arm, key in [("control", "paid"), ("free_delivery", "free")]:
        expected = (
            u[u.experiment_group == arm].groupby("city").variable.mean()
            * u.city.value_counts()
            - cost
        )
        assert np.allclose(
            actual.loc[expected.index, key], expected, rtol=0, atol=0.00001
        )
        assert abs(actual.at["Network", key] - expected.sum()) < 0.00001
