"""Regression coverage for fee policy, disclosure and unsupported scopes."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from src.metrics import capacity, csv, cube, scenario, summarize
from src.qa import SAMPLES, ask


@pytest.mark.parametrize(
    "question",
    [
        "Night repeat rate in Delhi?",
        "Night repeat rate before launch?",
        "Experiment lift in Pune",
        "Experiment lift in week two?",
        "Night on-time for Kolkata?",
        "What is the night repeat rate in Delhi?",
        "Mumbai night repeat rate",
        "Experiment lift in W2",
        "Night repeat rate for control",
        "Night on time in September",
        "What is the night repeat rate in the last month?",
        "Best night contribution margin city before launch",
        "Night repeat rate excluding Mumbai",
        "AOV for day 5",
        "Night repeat rate or experiment lift",
    ],
)
def test_out_of_scope(question):
    title, frame, sql = ask(question)
    assert "Unsupported" in title and frame is None and not sql


def test_direction_and_supported_metrics():
    assert all(ask(q)[2] for q in SAMPLES)
    assert ask("Best night contribution margin city?")[1].iloc[0].city == "Bengaluru"
    assert (
        ask("Which city has the worst night contribution margin?")[1].iloc[0].city
        == "Hyderabad"
    )
    assert "lose INR 21.52" in ask("Are night orders making or losing money?")[0]
    for q, i in [
        ("Refund rate", 9),
        ("AOV", 4),
        ("contribution margin per night order", 6),
    ]:
        assert csv("answers").iloc[i - 1].answer in ask(q)[0]


def test_replay_from_release_values():
    table = csv("city_policy").set_index("city")
    assert table.loc["Network", "assigned"] == 42000
    for city, paid, free in [
        ("Bengaluru", 75430, -109314),
        ("Mumbai", -6086, -161126),
        ("Hyderabad", -210871, -316978),
        ("Gurugram", -226502, -304977),
        ("Network", -368029, -892395),
    ]:
        assert round(table.loc[city, "paid"]) == paid
        assert round(table.loc[city, "free"]) == free
    assert table.loc["Bengaluru", "paid_low"] > 0
    assert table.loc["Mumbai", "paid_low"] < 0 < table.loc["Mumbai", "paid_high"]
    r = table.loc["Network"]
    assert (
        r.cost == 2060800
        and round(r.saving, 2) == 263484.51
        and round(r.paid_unit, 2) == -13.48
    )
    for col in ["paid", "free", "cost", "observed", "saving", "paid_orders"]:
        assert np.isclose(r[col], table.drop("Network")[col].sum())
    assert np.allclose(table.saving, table.paid - table.observed)
    assert round(scenario(capacity(), 10).projected_cm.sum()) == -488585
    assert round(scenario(capacity(), 10, -5).projected_cm.sum()) == -327198


def test_decisions_and_robustness():
    e = csv("effects")
    assert np.allclose(e.bonferroni_p, (e.p * 10).clip(upper=1))
    assert e.bonferroni_p[3] < 0.05 < e.bonferroni_p[8]
    w = csv("weekly").query("metric=='Night orders / user'")
    assert np.allclose(
        w.lift_pct,
        [36.573, 27.188, 12.047, 14.423, 10.191, 12.509, 7.467, -0.029],
        atol=0.001,
    )
    g = csv("day_stores").iloc[0]
    assert (
        g.enabled_n == 16
        and g.others_n == 12
        and g.low < 0 < g.high
        and round(g.gap_pp, 2) == 0.64
    )
    assert round(csv("balance").set_index("feature").loc["tenure", "p"], 3) == 0.009
    s = csv("forecast_sensitivity").query("city=='Network'")
    for model, errors in [
        ("Last day", [21.9, 11, 14.9]),
        ("14-day mean", [15.7, 11, 14.5]),
    ]:
        assert np.allclose(s[s.model == model].mae, errors, atol=0.05)


def test_release_grains():
    x = cube()
    y = csv("hourly")
    b = pd.read_parquet("outputs/buyers.parquet")
    for f, key in [(x, "n"), (y, "n"), (b, "buyers")]:
        assert f[key].min() >= 5
        assert not {"order_id", "customer_id", "rider_id", "created_at"} & set(
            f.columns
        )
    for field in ["n", "gmv", "fixed", "cm", "timely", "refunded"]:
        assert np.allclose(
            summarize(x, ["store_id", "band"])[field],
            summarize(y, ["store_id", "band"])[field],
        )
    assert round(x.query("night and arm=='control'").cm.sum()) == -112991
    assert csv("capacity")["empty"].sum() == 0


def test_memo_and_setup():
    pages = PdfReader("reports/Night_Owl.pdf").pages
    memo = pages[0].extract_text()
    for word in [
        "263,485",
        "75,430",
        "-6,086",
        "-368,029",
        "36.6%",
        "-0.03%",
        "28.35%",
        "66.58%",
        "each week",
    ]:
        assert word in memo
    for filename, index in [("cleaning", 8), ("economics", 9)]:
        sql = Path(f"sql/{filename}.sql").read_text()
        assert "".join(sql.split()) in "".join(pages[index].extract_text().split())
    a = csv("answers")
    assert "3,461" in a.interpretation[9] and "-34.44" in a.interpretation[5]


def test_opening_and_allocation():
    a = AppTest.from_file("app.py", default_timeout=60).run()
    assert not a.exception
    assert (
        a.metric[0].value == "29,343"
        and a.metric[3].value == "-₹21.52"
        and a.metric[4].value == "85.72%"
    )
    next(s for s in a.selectbox if s.label == "Experiment group").set_value(
        "control"
    ).run()
    assert "Allocated share" in a.warning[0].value
    a.radio[0].set_value("Unit economics").run()
    assert not a.exception and any(
        "What if everyone paid" in h.value for h in a.subheader
    )
    assert any("₹75,430.20" in frame.value.to_string() for frame in a.dataframe)
