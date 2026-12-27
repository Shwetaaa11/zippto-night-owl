"""Zippto Night Owl. Public app reads aggregates only."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.metrics import OUT, capacity, csv, cube, repeat, scenario, scope, summarize
from src.qa import SAMPLES, ask

st.set_page_config(page_title="Night Owl | Zippto", layout="wide", page_icon="🌙")
navy, teal, red, amber = "#113452", "#008578", "#BB414C", "#B56B08"
st.markdown(
    """<style>
.block-container{padding-top:4.1rem;max-width:1450px}
[data-testid="stMetric"]{background:white;border:1px solid #dbe5ee;border-radius:12px;padding:13px 16px}
[data-testid="stMetricValue"]{font-size:clamp(1.15rem,2vw,1.8rem);font-weight:650}
.hero{background:#0E2C48;color:#fff;padding:21px 26px;border-radius:15px;margin-bottom:5px}
.hero small{color:#7FE0CD;font-weight:700;letter-spacing:2px}
.hero h1{color:white;font-size:1.9rem;letter-spacing:-.4px;padding:.35rem 0}
.hero div{font-size:.92rem;color:#e1edf7}
h3{font-size:1.15rem!important} [data-testid="stSidebar"] h2{color:#0a615c}
@media(max-width:650px){.hero h1{font-size:1.4rem}.block-container{padding:3.6rem 1rem}}
</style>""",
    unsafe_allow_html=True,
)


@st.cache_data
def load():
    return cube(), pd.read_parquet(OUT / "buyers.parquet")


@st.cache_data
def read(name):
    return csv(name)


def chart(fig, h=300):
    fig.update_layout(
        template="plotly_white",
        height=h,
        margin={"l": 12, "r": 15, "t": 20, "b": 12},
        font={"color": navy, "size": 12},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": -0.22},
        colorway=[teal, navy, red, amber],
    )
    fig.update_yaxes(gridcolor="#DCE6EE")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, theme=None)


def table(x):
    labels = {
        "n": "Orders",
        "wk": "Week",
        "unit_cm": "CM / order",
        "net_gmv": "Net GMV",
        "gmv": "GMV",
        "cm": "CM",
        "aov": "AOV",
        "cm_pct": "CM %",
        "on_time_pct": "On time %",
        "refund_pct": "Refund %",
        "actual_per_night": "Orders / night",
        "required": "Required ₹ / order",
        "per_order": "Pre-store ₹ / order",
        "break_even": "Break-even volume",
        "smd": "Std. difference",
        "p": "p-value",
        "ever": "Night buyer",
    }
    labels.update(
        paid="All paid",
        free="All free" if "paid" in x else "Free",
        paid_low="Paid 95% low",
        paid_high="Paid 95% high",
        paid_unit="Paid CM / order",
    )
    financial = {
        "unit_cm",
        "net_gmv",
        "gmv",
        "cm",
        "aov",
        "required",
        "per_order",
        "cost",
        "projected_cm",
        "refunded",
        "discount",
        "delivery_fee",
        "revenue",
        "rider",
        "pack",
        "variable_cm",
        "fixed",
        "idle",
        "unit_var",
        "cm_per_order",
        "fixed_per_order",
        "variable_cost",
        "before_store",
        "store_cost",
        "margin",
        "observed",
        "paid",
        "paid_low",
        "paid_high",
        "paid_unit",
        "saving",
    }
    if "paid" in x:
        financial.add("free")
    display = x.copy()
    for key in x.select_dtypes(include="number"):
        if key in financial:
            display[key] = x[key].map(money)
        elif key in ("p", "bonferroni_p"):
            display[key] = x[key].map(lambda v: f"{v:.3g}")
        else:
            decimals = (
                3
                if key
                in (
                    "difference",
                    "low",
                    "high",
                    "control",
                    "free",
                    "smd",
                    "lift_pct",
                    "pct",
                    "growth_pct",
                )
                else (0 if x[key].dropna().mod(1).eq(0).all() else 2)
            )
            display[key] = x[key].map(
                lambda v, decimals=decimals: (
                    f"{v:,.{decimals}f}" if pd.notna(v) else "—"
                )
            )
    st.dataframe(
        display.rename(
            columns=lambda k: labels.get(k, k.replace("_", " ").capitalize())
        ),
        hide_index=True,
        width="stretch",
    )


def cards(items):
    for c, (label, val) in zip(st.columns(len(items)), items):
        c.metric(label, val)


def money(v):
    return ("-" if v < 0 else "") + f"₹{abs(v):,.2f}" if pd.notna(v) else "—"


def pct(v):
    return f"{v:.2f}%" if pd.notna(v) else "—"


def line(df, x, y, label, color=teal):
    return go.Scatter(
        x=df[x],
        y=df[y],
        mode="lines+markers",
        name=label,
        line={"color": color, "width": 2.5},
        marker={"size": 5},
    )


def interval(df, label):
    return go.Figure(
        go.Scatter(
            x=df[label],
            y=df.difference,
            error_y={"type": "data", "array": df.high - df.difference},
            mode="markers+lines",
            line_color=teal,
        )
    ).add_hline(y=0, line_dash="dot", line_color=red)


data, buyers = load()
pages = [
    "Executive overview",
    "Unit economics",
    "Experiment lab",
    "Customers",
    "Forecast & scenarios",
    "Quality & answers",
    "Ask the data",
]
with st.sidebar:
    st.markdown("## ◒  Night Owl")
    st.caption("ZIPPTO  /  OPERATING REVIEW")
    page = st.radio("Workspace", pages, label_visibility="collapsed")
    st.divider()
    st.caption("28 Sep – 22 Nov 2026 · IST  \nDelivered orders · INR")
idx = pages.index(page)
subtitles = [
    "Track delivery performance and the margin left after store costs.",
    "Separate order economics from the cost of keeping stores open.",
    "Compare all assigned customers, including those who never ordered.",
    "Separate buyer selection from the effect of the fee waiver.",
    "Plan the next 28 nights under an unchanged service policy.",
    "Trace each result to the source files and executable SQL.",
    "Explore the verified launch results with a limited question set.",
]
st.markdown(
    f'<section class="hero"><small>ZIPPTO &nbsp; / &nbsp; NIGHT OWL &nbsp; • &nbsp; 0{idx + 1}</small><h1>{page}</h1><div>{subtitles[idx]}</div></section>',
    unsafe_allow_html=True,
)
if idx < 2:

    def pick(label, values):
        return st.selectbox(
            label,
            [None] + list(values),
            index=1 if label == "Period" else 0,
            format_func=lambda x: "All" if x is None else str(x),
        )

    with st.sidebar:
        city = pick("City", sorted(data.city.unique()))
        store = (
            pick("Store", sorted(data.loc[data.city == city, "store_id"].unique()))
            if city
            else None
        )
        band = pick("Hour band · IST", sorted(data.band.unique()))
        period = (
            pick("Period", ["Night", "Day"])
            if not band
            else ("Night" if band in ["00-02", "02-04"] else "Day")
        )
        wk = pick("Week", range(1, 9))
        arm = pick("Experiment group", ["control", "free_delivery"])
        st.caption(
            "Choose a city for store detail. W1 begins 28 Sep. End hours are exclusive."
        )
    filters = {
        "city": city,
        "store_id": store,
        "band": band,
        "night": None if period is None else period == "Night",
        "wk": wk,
        "arm": arm,
    }
    x = scope(data, filters)
    st.caption(
        "  ·  ".join(
            [
                city or "All cities",
                store or "All stores",
                period or "Day + night",
                band or "All hours",
                f"W{wk}" if wk else "All weeks",
                arm or "Both arms",
            ]
        )
    )
    if arm or band:
        st.warning(
            "Allocated share of observed store costs. A filtered arm or hour cannot estimate a policy change. See the full eight-week replay in Unit economics."
        )
    if x.empty:
        st.info(
            "No deliveries or allocated costs for this selection. Try another store or period."
        )
        st.stop()
    s = summarize(x.assign(total="All"), "total").iloc[0]
    if s.n == 0:
        st.warning(f"No deliveries. Allocated idle expense {money(s.idle)}.")
        st.stop()
    group = summarize(x, "city").sort_values("unit_cm")
    by_time = summarize(x, "night")
    by_time["period"] = np.where(by_time.night, "Night", "Day")
    if idx == 0:
        cards(
            [
                ("Delivered orders", f"{s.n:,.0f}"),
                ("Gross GMV", f"₹{s.gmv:,.0f}"),
                ("Gross AOV", money(s.aov)),
            ]
        )
        cards(
            [
                ("CM / order", money(s.unit_cm)),
                ("Repeat in selection", pct(repeat(buyers, filters))),
                ("On time", pct(s.on_time_pct)),
            ]
        )
        night = read("periods").iloc[0]
        itt = read("effects")
        policy = read("city_policy").iloc[-1]
        st.info(
            f"Network decision · End the blanket waiver. At ₹25, estimated eight-week savings are {money(policy.saving)}, leaving {money(policy.paid)}. Night CM is {money(night.cm / night.n)} per order. Free delivery raised frequency {itt.lift_pct.iloc[0]:.1f}% but reduced pre-store CM by ₹{abs(itt.difference.iloc[3]):.2f} per assigned user."
        )
        trends = summarize(x, ["wk", "night"])
        a, b = st.columns(2)
        for panel, key, title in [
            (a, "n", "Weekly orders"),
            (b, "unit_cm", "Contribution per order · ₹"),
        ]:
            with panel:
                st.subheader(title)
                fig = go.Figure()
                for flag, g in trends.groupby("night"):
                    fig.add_trace(
                        line(
                            g,
                            "wk",
                            key,
                            "Night" if flag else "Day",
                            teal if flag else navy,
                        )
                    )
                fig.update_xaxes(title="Launch week", dtick=1)
                chart(fig, 255)
        st.subheader("Delivery comparison")
        promises = read("promises").set_index("night")
        st.caption(
            f"Network context · Night promises allow {promises.loc[True, 'promised_minutes']:.0f} minutes. Within 10 minutes, {promises.loc[True, 'within_ten_pct']:.2f}% of night orders arrived versus {promises.loc[False, 'within_ten_pct']:.2f}% by day."
        )
        table(
            by_time[
                [
                    "period",
                    "n",
                    "gmv",
                    "aov",
                    "unit_cm",
                    "cm",
                    "on_time_pct",
                    "refund_pct",
                ]
            ]
        )
        st.subheader("Cities · lowest unit margin first")
        table(group[["city", "n", "net_gmv", "aov", "cm", "unit_cm", "cm_pct"]])
        st.caption(
            "Repeat counts customers with two or more deliveries within the selected scope. Select Night for the official night repeat metric."
        )
    else:
        cards(
            [
                ("Contribution", money(s.cm)),
                ("CM / net revenue", pct(s.cm_pct)),
                ("Idle cost", money(s.idle)),
            ]
        )
        a, b = st.columns(2)
        with a:
            st.subheader("Bridge per delivery · ₹")
            chart(
                go.Figure(
                    go.Waterfall(
                        x=[
                            "Goods¹",
                            "Discount¹",
                            "Fee",
                            "Rider",
                            "Pack",
                            "Store",
                            "CM",
                        ],
                        measure=["relative"] * 6 + ["total"],
                        y=[
                            s.gmv * 0.22 / s.n,
                            -s.discount * 0.22 / s.n,
                            s.delivery_fee / s.n,
                            -s.rider / s.n,
                            -s.pack / s.n,
                            -s.fixed / s.n,
                            0,
                        ],
                        increasing={"marker_color": teal},
                        decreasing={"marker_color": red},
                        totals={"marker_color": navy},
                    )
                )
            )
            st.caption(
                "¹ Goods and discounts enter at 22%. Refunds reduce net GMV separately."
            )
        with b:
            coarse = bool(wk or arm)
            key = "band" if coarse else "hr"
            detail = (
                x
                if coarse
                else scope(
                    read("hourly"),
                    {k: v for k, v in filters.items() if k not in ("wk", "arm")},
                )
            )
            st.subheader(("Hour band" if coarse else "Hourly") + " CM per order · ₹")
            mat = summarize(detail, ["city", key]).pivot(
                index="city", columns=key, values="unit_cm"
            )
            if not coarse:
                mat.columns = [f"{int(h):02}" for h in mat.columns]
            chart(
                px.imshow(
                    mat,
                    aspect="auto",
                    color_continuous_scale=[red, "#FFFAF1", teal],
                    color_continuous_midpoint=0,
                    labels={"x": "Hour IST", "y": "", "color": "₹"},
                    text_auto=".1f" if len(mat.columns) < 9 else False,
                )
            )
            st.caption(
                "Week or arm selections use hour bands to avoid single-order cells. Store cost is allocated across the full store-night before filtering."
            )
        st.subheader("What if everyone paid ₹25? · Full network")
        st.caption(
            "All cities and eight weeks, independent of sidebar selections. We scale each arm’s contribution per assigned customer to its city population and deduct the full schedule once. Demand follows each arm including early behaviour. Capacity, costs and spillovers are assumed unchanged."
        )
        policy = read("city_policy")
        table(
            policy[
                [
                    "city",
                    "observed",
                    "paid",
                    "free",
                    "saving",
                    "paid_unit",
                    "paid_low",
                    "paid_high",
                ]
            ]
        )
        st.caption(
            "Paid limits use 4,000 customer bootstrap draws within each city’s control group. Keep Bengaluru paid. Trial Mumbai for four weeks and require nonnegative CM every week. Check avoidable costs before consolidating Gurugram or Hyderabad."
        )
        st.download_button(
            "Export city policy estimates",
            policy.to_csv(index=False),
            "city_policy.csv",
            "text/csv",
        )
        st.subheader("Store detail · allocated P&L")
        table(summarize(x, "store_id").sort_values("unit_cm"))
        st.subheader("Night break-even · whole store-nights")
        st.caption(
            "City, store and week apply here. Both groups and all four night hours share the schedule."
        )
        full = scope(data, {"city": city, "store_id": store, "wk": wk})
        cal = scope(read("capacity"), {"city": city, "store_id": store, "wk": wk})
        z = summarize(full[full.night], "store_id").merge(
            cal.groupby("store_id", as_index=False)[
                ["eligible", "empty", "cost"]
            ].sum(),
            on="store_id",
        )
        if len(z):
            table(
                scenario(z)[
                    [
                        "store_id",
                        "eligible",
                        "empty",
                        "cost",
                        "actual_per_night",
                        "break_even",
                        "per_order",
                        "required",
                        "unit_cm",
                    ]
                ]
            )
        else:
            st.caption("No enabled store in this scope.")
    st.download_button(
        "Export selected economics",
        summarize(x, ["city", "store_id", "wk", "band", "arm"]).to_csv(index=False),
        "selected.csv",
        "text/csv",
    )
elif idx == 2:
    e = read("effects")
    d = read("diagnostics").iloc[0]
    st.caption("Full experiment · free delivery minus control · 95% intervals")
    cards(
        [
            ("Assigned", f"{d.assigned:,.0f}"),
            ("Frequency lift", pct(e.lift_pct.iloc[0])),
            ("Night CM Δ / user¹", money(e.difference.iloc[3])),
        ]
    )
    st.caption(
        "¹ Before shared store costs. The primary outcome is night orders per assigned customer. Other outcomes are exploratory."
    )
    k = st.selectbox("Weekly outcome", read("weekly").metric.unique())
    week = read("weekly").query("metric==@k")
    a, b = st.columns(2)
    with a:
        st.subheader("Assigned groups")
        chart(
            go.Figure(
                [
                    line(week, "wk", "control", "Control", navy),
                    line(week, "wk", "free", "Free delivery"),
                ]
            ).update_yaxes(rangemode="tozero")
        )
    with b:
        st.subheader("Difference by week · 95% CI")
        chart(interval(week, "wk"))
    t = read("novelty").iloc[0]
    st.info(
        f"Frequency effect, weeks 5–8 minus 1–4: {t.difference:+.4f} per user/week [{t.low:.4f}, {t.high:.4f}]. Eight weeks cannot establish habit."
    )
    lifts = read("weekly").query("metric=='Night orders / user'").lift_pct
    st.caption(
        f"Order lift fell from {lifts.iloc[0]:.1f}% to {lifts.iloc[-1]:.3f}%. A single week cannot establish permanence. Across ten outcomes, the Bonferroni threshold is 0.005. All-day variable CM (p = {e.p.iloc[8]:.3f}) is suggestive. Night variable CM remains significant."
    )
    table(week)
    st.subheader("Eight-week effects")
    table(e)
    st.caption(
        "Conversion differences are percentage points. AOV is gross GMV per night order. Lift is omitted for nonpositive baselines and changes. Treat allocation effects as descriptive."
    )
    with st.expander("Integrity, balance and interval checks"):
        st.write(
            f"SRM p = {d.srm_p:.3f} against 50:50. Largest absolute standardized difference {d.max_abs_smd:.3f}. {int(d.zero_post):,} users placed no post orders. Frequency bootstrap interval [{d.bootstrap_low:.4f}, {d.bootstrap_high:.4f}]."
        )
        st.caption(
            "Tenure differs slightly (absolute standardized difference 0.026). See pre-launch checks below."
        )
        table(read("balance"))
        table(read("fees"))
elif idx == 3:
    st.caption("All assigned customers · equal eight-week windows · unfiltered")
    h = read("customers_ever")
    e = read("effects").iloc[6]
    d = read("diagnostics").iloc[0]
    cards(
        [
            ("Night buyers", f"{h.buyers.sum():,}"),
            ("Night repeat", pct(h.repeat_pct.max())),
            ("Day orders Δ / user", f"{e.difference:+.3f}"),
        ]
    )
    st.subheader("Do night buyers also order more by day?")
    table(h)
    st.write(
        f"Adjusted buyer association {d.adjusted_association:+.3f} [{d.assoc_low:.3f}, {d.assoc_high:.3f}]. Selection remains. The randomized waiver effect on day orders spans {e.low:+.3f} to {e.high:+.3f} per user."
    )
    g = read("day_stores").iloc[0]
    st.caption(
        f"Night buying occurs after assignment. Treat the regression as descriptive. Mean store-level daytime growth was {g.enabled_pct:.2f}% at 16 enabled stores versus {g.others_pct:.2f}% at 12 others. Gap {g.gap_pp:+.2f} points [95% Welch {g.low:.2f}, {g.high:.2f}]. Store selection was observational."
    )
    st.subheader("Share active by first night purchase week · %")
    cohort = read("cohorts").pivot(index="start_wk", columns="wk", values="return_pct")
    chart(
        px.imshow(
            cohort,
            text_auto=".0f",
            color_continuous_scale=["#E3F3F1", teal],
            labels={"y": "First week", "x": "Activity week"},
            aspect="auto",
        )
    )
    st.caption(
        "Blank cells precede first purchase. Later cohorts have less time to repeat."
    )
    table(read("customers_segment").rename(columns={"segment": "Pre-launch orders"}))
elif idx == 4:
    f = read("forecast")
    city = st.selectbox(
        "Forecast area", ["Network"] + sorted(data.city.unique().tolist())
    )

    def area(t):
        return t[t.city == city]

    fc = area(f)
    hist = area(read("history"))
    sc = area(read("scores"))
    model = f.model.iloc[0]
    best = sc[sc.model == model].iloc[0]
    cards(
        [
            ("Next 28 nights", f"{fc.prediction.sum():,.0f}"),
            ("Daily MAE", f"{best.mae:.1f}"),
            ("WAPE", pct(best.wape)),
        ]
    )
    st.subheader(f"{model} · chosen by network MAE")
    bt = area(read("backtest"))
    bt = bt[(bt.model == model) & (bt.origin == bt.origin.max())]
    fig = go.Figure(
        [
            line(hist, "date", "orders", "Observed", navy),
            line(bt, "date", "prediction", "Final backtest", amber),
        ]
    )
    for bound in ["low", "high"]:
        fig.add_trace(
            go.Scatter(
                x=fc.date,
                y=fc[bound],
                mode="lines",
                line_width=0,
                fill="tonexty" if bound == "high" else None,
                fillcolor="rgba(0,135,125,.16)",
                showlegend=False,
            )
        )
    fig.add_trace(line(fc, "date", "prediction", "Forecast"))
    chart(fig)
    st.caption(
        "Shading uses the 90th percentile absolute daily backtest error. Three overlapping origins give limited evidence. Keep the same service and waiver mix."
    )
    with st.expander("Model comparison and daily forecast"):
        st.caption(
            "Model choice and scores share overlapping folds without a holdout. City winners vary. Shading has no verified coverage. Below are 14-day MAEs after days 28, 35 and 42 as a sensitivity check."
        )
        table(
            area(read("forecast_sensitivity"))
            .pivot(index="origin", columns="model", values="mae")
            .reset_index()
        )
        table(sc)
        table(fc)
        st.download_button(
            "Export forecast", fc.to_csv(index=False), "forecast.csv", "text/csv"
        )
    st.subheader("What would close the gap?")
    st.caption(
        "Hypothetical replay of eight observed weeks. Full store schedule held constant. Fee and discount sliders change the average per order independently of demand."
    )
    a, b = st.columns(2)
    v = a.slider("Volume change (%)", -50, 150, 0, 5)
    r = b.slider("Rider cost change (₹)", -20, 20, 0)
    fee = a.slider("Fee change (₹)", -10, 25, 0)
    disc = b.slider("Discount change (₹)", -10, 40, 0)
    z = scenario(capacity(data=data), v, r, fee, disc)
    if city != "Network":
        z = area(z)
    st.metric(
        "Scenario CM",
        money(z.projected_cm.sum()),
        money(z.projected_cm.sum() - z.cm.sum()) + " vs observed",
    )
    table(
        z[
            [
                "city",
                "actual_per_night",
                "break_even",
                "required",
                "per_order",
                "cm",
                "projected_cm",
            ]
        ]
    )
    st.caption(
        "Break-even is orders per eligible store-night. A blank means no finite volume covers fixed cost."
    )
elif idx == 5:
    au = read("audit")
    ans = read("answers")
    st.caption("Official scope · Q1 all 16 weeks, Q10–11 raw, others since launch")
    st.download_button(
        "Download 12 answers with SQL",
        (OUT / "answers.csv").read_bytes(),
        "answers.csv",
        "text/csv",
    )
    st.caption(
        "Step 0 · Run sql/cleaning.sql then sql/economics.sql. The orders table holds cleaned deliveries. The observed calendar has zero empty nights."
    )
    for i in ans.itertuples():
        with st.expander(f"Q{i.number:02}   ·   {i.answer}"):
            st.markdown(i.question)
            st.write(f"{i.definition} · {i.unit} · {i.window}")
            st.code(i.sql, language="sql")
            st.caption(
                f"Second Python implementation {i.status} · {i.python} · {i.interpretation}"
            )
    st.subheader("Cleaning reconciliation")
    table(au[au.before > au.after][["issue", "before", "affected", "after"]])
    st.caption(
        "City and time flags overlap the row reductions. They are corrections, not exclusions."
    )
    table(au)
    st.caption(
        "Overlaps among flags, including UTC, aliases, duplicates, tests and other statuses"
    )
    table(read("overlap"))
    st.caption(
        "Service check · a common 10-minute target differs from the official promise KPI."
    )
    table(read("promises"))
    if (OUT / "metrics.csv").exists():
        table(read("metrics"))
else:
    st.caption(
        "Deterministic question matching · network since launch · no external AI service"
    )
    sample = st.selectbox("Supported questions", SAMPLES)
    typed = st.text_input("Or ask in your own words", max_chars=180)
    if st.button("Check answer", type="primary"):
        title, result, sql = ask(typed or sample)
        st.subheader(title)
        if result is not None:
            table(result)
        if sql:
            st.caption(
                "Source · validated answers or aggregate sales and capacity. No user text is run as SQL."
            )
            st.code(sql, language="sql")
st.divider()
st.caption(
    "Zippto Night Owl   /   v1.1   •   Night 00:00–04:00 IST, end exclusive   •   CM = contribution margin"
)
