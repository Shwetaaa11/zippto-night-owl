"""A4 report built from the same exported tables as the app."""

from pathlib import Path

import numpy as np
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from .metrics import capacity, csv, scenario, summarize

root = Path("reports")
root.mkdir(exist_ok=True)
W, H = A4
navy = "#102E49"
teal = "#00786F"
red = "#B03947"
muted = "#49637A"
light = "#EFF5F8"
rule = "#D5E1E8"
white = "#FFFFFF"
gold = "#B56911"
ans = csv("answers")
n, d = [r for _, r in csv("periods").iterrows()]
e = csv("effects")
freq, conv, aov, impact, day = e.iloc[0], e.iloc[1], e.iloc[2], e.iloc[3], e.iloc[6]
cities = scenario(capacity()).sort_values("unit_cm", ascending=False)
diag = csv("diagnostics").iloc[0]
weekly = csv("weekly").query("metric=='Night orders / user'")
drift = csv("novelty").iloc[0]
f = csv("forecast")
network = f[f.city == "Network"]
score = csv("scores").query("city=='Network'")
cal = csv("capacity")
au = csv("audit")
h = csv("customers_ever")


def num(v, k=2):
    return f"{v:,.{k}f}"


def ci(r, k=3):
    return f"[{num(r.low, k)}, {num(r.high, k)}]"


def unit(row):
    return row.cm / row.n


def box(x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, H - y - h, w, h, fill=1, stroke=0)


def stroke(x, y, X, Y, color=rule, width=0.7):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.line(x, H - y, X, H - Y)


def txt(x, y, s, size=10, col=navy, b=False, right=False, font=None):
    font = font or ("Helvetica-Bold" if b else "Helvetica")
    c.setFillColor(HexColor(col))
    c.setFont(font, size)
    s = str(s)
    length = stringWidth(s, font, size)
    assert x - length > 18 if right else x + length < W - 18, (page, y, s, length)
    (c.drawRightString if right else c.drawString)(x, H - y, s)


def para(y, s, x=42, w=510, size=10.5, step=15, col=muted, b=False):
    for ln in simpleSplit(s, "Helvetica-Bold" if b else "Helvetica", size, w):
        txt(x, y, ln, size, col, b)
        y += step
    return y


def start(section, title, sub):
    global page
    page += 1
    box(0, 0, W, 8, teal)
    txt(42, 42, "ZIPPTO    /    NIGHT OWL", 11, teal, True)
    txt(553, 42, section.upper(), 9, muted, True, True)
    txt(42, 84, title, 23, navy, True)
    para(108, sub, size=10)
    stroke(42, 796, 553, 796)
    txt(
        42,
        814,
        "ZIP PTO   /   V1.1      +      28 SEP - 22 NOV 2026      +      IST      +      INR".replace(
            "ZIP PTO", "ZIPPTO"
        ),
        8,
        muted,
    )
    txt(553, 814, f"{page:02}", 9, navy, True, True)


def heading(y, s):
    txt(42, y, s, 13, navy, True)


def panel(y, label, body, height=80):
    box(42, y, 511, height, light)
    box(42, y, 3, height, teal)
    txt(55, y + 20, label, 11, teal, True)
    end = para(y + 39, body, 55, 481, 10, 14, navy)
    assert end <= y + height + 10, (page, label, end)


def table(y, headers, rows, widths, ht=24, size=9.5):
    assert sum(widths) <= 512
    for j, row in enumerate([headers] + list(rows)):
        box(42, y, sum(widths), ht, navy if not j else (light if j % 2 else white))
        x = 42
        for i, (v, w) in enumerate(zip(row, widths, strict=True)):
            font = "Helvetica-Bold" if not j or not i else "Helvetica"
            fs = min(size, (w - 12) * 1000 / max(1, stringWidth(str(v), font, 1000)))
            assert fs > 7, (v, fs)
            txt(
                x + w - 7 if i else x + 7,
                y + ht * 0.66,
                v,
                fs,
                white if not j else (red if str(v).startswith("-") else navy),
                right=bool(i),
                font=font,
            )
            x += w
        y += ht
    return y


def finish():
    c.showPage()


pol = csv("city_policy")
g = csv("day_stores").iloc[0]
tenure = csv("balance").query("feature=='tenure'").iloc[0]
sensitivity = csv("forecast_sensitivity").query("city=='Network'")


def errors(model):
    return " / ".join(
        f"{v:.1f}" for v in sensitivity.loc[sensitivity.model == model, "mae"]
    )


def memo():
    r = pol.iloc[-1]
    service = csv("promises").set_index("night")
    start(
        "Decision memo    /    CFO + Head of Growth",
        "End the waiver. Keep Bengaluru paid.",
        "28 September to 22 November 2026    /    00:00 to 04:00 IST    /    Eight-week contribution in INR",
    )
    panel(
        130,
        f"ESTIMATED SAVING    /    INR {r.saving:,.0f} OVER EIGHT WEEKS",
        f"At a fee of INR 25 the loss would fall from INR {abs(r.observed):,.0f} to INR {abs(r.paid):,.0f}. The network would still lose INR {abs(r.paid_unit):.2f} per night order. Observed volume averaged {n.n / cal.eligible.sum():.1f} orders per shift against {n.fixed / cal.eligible.sum() / (n.variable_cm / n.n):.1f} needed at the current mix.",
        86,
    )
    heading(244, "1   /   Bengaluru can cover the shift at INR 25")
    table(
        258,
        ["Market", "Observed", "All paid", "All free", "Paid 95% range"],
        [
            [
                x.city,
                num(x.observed, 0),
                num(x.paid, 0),
                num(x.free, 0),
                f"{x.paid_low:,.0f} to {x.paid_high:,.0f}",
            ]
            for x in pol.itertuples()
        ],
        [94, 87, 86, 87, 157],
        ht=22,
    )
    para(
        407,
        "Scale each city arm’s pre-store contribution per assigned user to the full city, then deduct all shifts once. Assume unchanged capacity and costs, no new spillovers and the same eight-week behaviour including early uptake. 95% ranges resample control users within city, including nonbuyers. Policy changes can move demand outside these ranges.",
        size=9.6,
        step=13,
    )
    heading(471, "2   /   Mumbai straddles break-even")
    para(
        492,
        "Keep Bengaluru at INR 25. Run Mumbai at INR 25 for four weeks and continue only if contribution after shift costs is at least zero in each week. In Gurugram and Hyderabad, consolidate only where avoidable costs exceed the contribution lost. Cutting hours while paying the full shift could deepen losses.",
    )
    heading(573, "3   /   The waiver bought frequency at a loss")
    para(
        594,
        f"Free delivery raised night orders per assigned user by {freq.lift_pct:.3f}% (change {freq.difference:+.3f}, 95% CI {ci(freq)}) but reduced pre-store night contribution by INR {abs(impact.difference):.2f} per user {ci(impact, 2)}. Lift fell from {weekly.lift_pct.iloc[0]:.1f}% in week 1 to {weekly.lift_pct.iloc[-1]:.2f}% in week 8. This does not establish a permanent effect. All-day evidence is suggestive. Eight weeks limit forecasts. Refund funding is unknown.",
    )
    panel(
        674,
        "GUARDRAILS    /    SERVICE AND RETENTION",
        f"On-time promises allow 15 minutes at night and 10 by day. Within ten minutes, night achieved {service.loc[True, 'within_ten_pct']:.2f}% versus {service.loc[False, 'within_ten_pct']:.2f}% by day. Operations should monitor this gap weekly. Growth should test narrower offers against paid holdouts and measure repeat after withdrawal and total contribution per assigned customer.",
        103,
    )
    finish()


def audit():
    start(
        "01    /    Evidence",
        "From event rows to delivered orders",
        "Source v1.1   /   3 August - 22 November 2026   /   112 dates, launch at the start of week nine",
    )
    heading(148, "Reconciliation in removal order")
    a = au[au.before > au.after]
    table(
        165,
        ["Rule", "Before", "Removed", "After"],
        [
            [r.issue, f"{r.before:,}", f"{r.affected:,}", f"{r.after:,}"]
            for r in a.itertuples()
        ],
        [206, 100, 100, 105],
    )
    heading(344, "Two corrections overlap those rows")
    para(
        366,
        f"Of all raw rows, {au.affected.iloc[0]:,} carried Z timestamps and {au.affected.iloc[1]:,} had city labels different from the store dimension. Convert UTC exactly once, keep app times in IST and apply the launch and hour tests only then. The store city agrees with customer and rider geography for non-test events.",
    )
    panel(
        430,
        "WHY EXACT ROW MATCHING FAILS",
        f"An order can reappear with a different city alias or timestamp encoding. Comparing all business fields after normalization explained every repeated ID. Dropping exact copies alone would leave {a.affected.iloc[1]:,} extra rows.",
        84,
    )
    heading(550, "Refunds belong to their parent")
    para(
        572,
        f"Strip the terminal -R after event deduplication. Sum absolute credits by original ID before joining. All {a.affected.iloc[-1]:,} credits match delivered parents and agree on customer and store. No linked total exceeds the basket. Refund timestamps can extend beyond the order window. Use the parent date.",
    )
    heading(654, "Traceability and limitations")
    para(
        675,
        "The build rejects unparseable times, conflicting normalized IDs, broken non-test keys, missing delivery times and impossible amounts. Missing promo codes remain unlabelled. On time includes delivery exactly at the promised minute. The archive contains no independent answer key, store closure log or refund funding split.",
    )
    para(
        765,
        "Evidence    sql/cleaning.sql   /   outputs/audit.csv   /   outputs/inventory.json",
        size=9,
        col=teal,
        b=True,
    )
    finish()


def economics():
    start(
        "02    /    Economics",
        "The store schedule turns margin negative",
        "Observed since launch   /   All amounts in INR   /   Gross baskets and earned revenue serve different purposes",
    )
    metrics = [
        ("Delivered orders", lambda x: x.n),
        ("Gross GMV", lambda x: x.gmv),
        ("Linked refunds", lambda x: x.refunded),
        ("Net GMV", lambda x: x.gmv - x.refunded),
        ("Discounts", lambda x: x.discount),
        ("Delivery fees", lambda x: x.delivery_fee),
        ("Net revenue", lambda x: x.revenue),
        ("Rider expense", lambda x: x.rider),
        ("Packaging", lambda x: x.pack),
        ("Pre-store contribution", lambda x: x.variable_cm),
        ("Store expense", lambda x: x.fixed),
        ("Contribution", lambda x: x.cm),
        ("Contribution / order", unit),
        ("Contribution / revenue (%)", lambda x: 100 * x.cm / x.revenue),
    ]
    table(
        140,
        ["Measure", "Night", "Day"],
        [
            [label, num(fn(n), 2 if i else 0), num(fn(d), 2 if i else 0)]
            for i, (label, fn) in enumerate(metrics)
        ],
        [215, 148, 148],
        19.5,
    )
    heading(465, "Night contribution bridge per order")
    vals = (
        np.array(
            [
                0.22 * n.gmv,
                -0.22 * n.discount,
                n.delivery_fee,
                -n.rider,
                -n.pack,
                -n.fixed,
            ]
        )
        / n.n
    )
    base = 585
    stroke(42, base, 553, base)
    prev = 0
    for j, (label, v) in enumerate(
        zip(["Goods", "Promo", "Fee", "Rider", "Pack", "Store", "CM"], [*vals, unit(n)])
    ):
        if j == 6:
            prev = 0
        x = 51 + j * 73
        limit = prev + v
        box(
            x,
            base - max(prev, limit) * 0.77,
            47,
            max(abs(v) * 0.77, 1),
            navy if j == 6 else (red if v < 0 else teal),
        )
        txt(x + 1, base - max(prev, limit) * 0.77 - 5, f"{v:+.2f}", 8.5, navy, True)
        txt(x, 621, label, 9, muted, True)
        prev = limit
    panel(
        643,
        "ACCOUNTING CHOICE",
        f"The cost sheet defines revenue as 22% of (gross GMV less discount) plus fees. Refunds reduce net GMV separately. If refunded goods also reverse 22% margin, night CM falls to INR {(n.cm - 0.22 * n.refunded) / n.n:.2f} per order and day CM to INR {(d.cm - 0.22 * d.refunded) / d.n:.2f}. Full refunds give {(n.cm - n.refunded) / n.n:.2f} and {(d.cm - d.refunded) / d.n:.2f}.",
        100,
    )
    para(
        767,
        "Costs    cost_sheet.json   /   cost_rider_by_hour.csv   /   sql/economics.sql",
        size=9,
        col=teal,
        b=True,
    )
    finish()


def geography():
    start(
        "03    /    Operations",
        "Observed gaps before changing the fee",
        "Full post-launch schedule   /   Order-weighted unit costs   /   Break-even assumes current mix",
    )
    table(
        139,
        ["City", "Orders", "CM / order", "Total CM", "Actual¹", "Needed¹"],
        [
            [
                r.city,
                num(r.n, 0),
                num(r.unit_cm),
                num(r.cm, 0),
                num(r.actual_per_night, 1),
                num(r.break_even, 1),
            ]
            for r in cities.itertuples()
        ],
        [107, 67, 86, 97, 74, 80],
    )
    para(
        280,
        "1   Average orders per enabled store-night. Required volume = shift cost / contribution before fixed costs per order. No finite target exists when this denominator is zero or negative.",
        size=9.5,
    )
    heading(334, "Allocated night CM per order by hour")
    x = csv("hourly")
    night = x[x.night]
    heat = summarize(night, ["city", "hr"]).pivot(
        index="city", columns="hr", values="unit_cm"
    )
    for j in range(4):
        txt(204 + j * 94, 360, f"0{j}:00", 9, muted, True)
    for i, r in enumerate(cities.itertuples()):
        y = 371 + i * 27
        txt(42, y + 17, r.city, 10, navy, True)
        for j, v in enumerate(heat.loc[r.city]):
            box(
                178 + 94 * j,
                y,
                91,
                24,
                "#F6DFDD" if v < -30 else ("#F9EBD6" if v < -5 else "#E6F2F1"),
            )
            txt(243 + 94 * j, y + 16, num(v), 10, navy, True, True)
    hr = summarize(x, "hr")
    worst = summarize(night, "store_id").sort_values("unit_cm").iloc[0]
    para(
        503,
        f"The best night hour starts at {int(hr[hr.hr < 4].sort_values('unit_cm').hr.iloc[-1]):02}:00. The best daytime hour starts at {int(hr.sort_values('unit_cm').hr.iloc[-1]):02}:00. {worst.store_id} has the lowest night unit result at INR {worst.unit_cm:.2f}. Saving an hour requires renegotiating the shift, since the supplied cost is per night.",
    )
    panel(
        568,
        "THE FULL CALENDAR",
        f"{cal.store_id.nunique()} enabled stores x 56 dates = {cal.eligible.sum():,.0f} scheduled nights, including {cal['empty'].sum():.0f} with no orders. Spread each shift equally over that store's deliveries. A zero-order expense would stay on the calendar and split evenly by hour and arm for display. These shares are accounting allocations.",
        103,
    )
    heading(708, "Commercial test at the observed fee mix")
    z = scenario(cities, volume=10, rider=-5)
    para(
        729,
        f"At +10% volume and INR 5 lower rider cost per order, the network would generate INR {z.projected_cm.sum():,.0f} over eight weeks. This hypothetical holds service quality, fees, store count and product mix fixed.",
    )
    finish()


def experiment():
    start(
        "04    /    Experiment",
        "More orders, less contribution per user",
        "Free night delivery versus paid control   /   Customer-level intention to treat   /   Eight-week totals",
    )
    panel(
        138,
        "PRIMARY OUTCOME",
        f"Frequency rose {freq.lift_pct:.3f}% relative to control. The estimated change is {freq.difference:+.4f} orders per user {ci(freq, 4)}. A second check with 2,000 within-arm user bootstrap draws gives [{diag.bootstrap_low:.4f}, {diag.bootstrap_high:.4f}].",
        78,
    )
    table(
        238,
        ["Outcome", "Control", "Free", "Change", "95% CI on change"],
        [
            [
                r.metric,
                num(r.control, 3),
                num(r.free, 3),
                num(r.difference, 3),
                ci(r, 3),
            ]
            for r in e.itertuples()
        ],
        [159, 70, 70, 77, 135],
        22,
        9,
    )
    para(
        502,
        "Conversion changes use percentage points. AOV and per-order margin are order-weighted ratios. For each arm use the customer residual (value minus ratio times order count) divided by mean count. This keeps repeated orders together. Estimate standard errors across users and use Welch intervals. Secondary intervals are pointwise and exploratory.",
        size=10,
        step=14,
    )
    heading(583, "What changed commercially")
    para(
        605,
        f"The conversion interval includes zero. Higher frequency did not cover forgone fees. The all-day pre-store result changed by INR {e.difference.iloc[8]:+.2f} per user {ci(e.iloc[8], 2)}. This is suggestive (p = {e.p.iloc[8]:.3f}). Of these two CM measures, only night pre-store CM clears 0.005 across ten outcomes (p = {impact.p:.1e}). Allocations cannot identify cash savings.",
    )
    heading(687, "Assignment integrity")
    para(
        709,
        f"{freq.n_control:,} control and {freq.n_free:,} free customers include {int(diag.zero_post):,} with no post orders. Against a 50/50 split, p = {diag.srm_p:.3f}. Largest absolute baseline standardized difference {diag.max_abs_smd:.3f}. Tenure differs slightly (p = {tenure.p:.3f}, SMD {tenure.smd:.3f}). Balance cannot prove randomization. Night fees match assignment at INR 25 versus 0.",
        size=10,
    )
    finish()


def customers():
    start(
        "05    /    Persistence",
        "The early boost faded by week eight",
        "Change in weekly night orders per assigned customer   /   Bars show pointwise 95% intervals",
    )
    base = 315
    for v in [-0.01, 0, 0.01, 0.02, 0.03, 0.04]:
        y = base - v * 3900
        stroke(80, y, 542, y, navy if v == 0 else rule)
        txt(74, y + 3, f"{v:.2f}", 8.5, muted, right=True)
    for i, r in enumerate(weekly.itertuples()):
        x = 107 + 58 * i
        stroke(x, base - r.low * 3900, x, base - r.high * 3900, teal, 2)
        for v in (r.low, r.high):
            stroke(x - 5, base - v * 3900, x + 5, base - v * 3900, teal, 1)
        box(x - 3, base - r.difference * 3900 - 3, 6, 6, navy)
        txt(x - 8, 373, f"W{r.wk}", 9, navy, True)
    panel(
        395,
        "SAME USERS, TWO HALF-PERIODS",
        f"Compute each user's mean weekly volume in weeks 5-8 minus weeks 1-4. Compare those changes between arms. The gap shrank by {abs(drift.difference):.4f} orders per user per week, 95% interval {ci(drift, 4)}. This measures fading over the test. It cannot establish why.",
        91,
    )
    heading(520, "Do night buyers place more day orders?")
    table(
        538,
        [
            "Post-launch group",
            "Customers",
            "Pre day / user",
            "Post day / user",
            "Change",
        ],
        [
            [
                "Night buyer" if r.ever else "No night orders",
                num(r.users, 0),
                num(r.baseline, 3),
                num(r.day, 3),
                num(r.change, 3),
            ]
            for r in h.itertuples()
        ],
        [140, 83, 100, 104, 84],
    )
    para(
        635,
        f"After adjustment for prior orders, tenure, city and assignment, the association (OLS with HC3 errors) was {diag.adjusted_association:+.3f} [{diag.assoc_low:.3f}, {diag.assoc_high:.3f}]. Buying at night is a post-assignment selection. Interpret this descriptively. Of {h.buyers.sum():,} night buyers, {h.repeaters.sum():,} repeated, with unequal time to return.",
    )
    para(
        721,
        f"The randomized waiver changed daytime orders by {day.difference:+.3f} per assigned user {ci(day)}. Mean store growth was {g.enabled_pct:.2f}% at 16 night stores vs {g.others_pct:.2f}% at 12 others. The observational gap of {g.gap_pp:+.2f} points {ci(g, 2)} gives no clear spillover evidence. Store selection was nonrandom.",
        col=navy,
        b=True,
        size=10,
    )
    finish()


def demand():
    start(
        "06    /    Planning",
        "Four weeks under the existing policy",
        "23 November - 20 December 2026   /   Night deliveries   /   City forecasts add to the network point forecast",
    )
    best = score.iloc[0]
    history = csv("history").query("city=='Network'")
    cost = cities.set_index("city")
    predicted = f.query("city!='Network'").groupby("city").prediction.sum()
    total = (predicted * cost.per_order - cost.cost / 2).sum()
    panel(
        135,
        f"{network.prediction.sum():,.0f} DELIVERIES   /   {best.model.upper()} BASELINE",
        f"At each city's observed pre-store margin and half the eight-week operating expense, this implies INR {total:,.0f} contribution. Ending the waiver would change these assumptions. Reforecast after any policy change.",
        79,
    )
    back = csv("backtest")
    bt = back[
        (back.city == "Network")
        & (back.model == best.model)
        & (back.origin == back.origin.max())
    ]

    def y(v):
        return 381 - (v - 380) * 0.55

    for t in [400, 450, 500, 550, 600]:
        stroke(78, y(t), 553, y(t))
        txt(69, y(t) + 3, str(t), 9, muted, right=True)
    dx = 474 / 83
    box(
        78 + 56 * dx,
        y(network.high.iloc[0]),
        27 * dx,
        y(network.low.iloc[0]) - y(network.high.iloc[0]),
        "#D4EDE9",
    )
    for start_i, vals, color in [
        (0, history.orders, navy),
        (28, bt.prediction, gold),
        (56, network.prediction, teal),
    ]:
        for j in range(1, len(vals)):
            stroke(
                78 + (start_i + j - 1) * dx,
                y(vals.iloc[j - 1]),
                78 + (start_i + j) * dx,
                y(vals.iloc[j]),
                color,
                1.7,
            )
    for x, label, color in [
        (78, "28 Sep   /   observed", navy),
        (238, "26 Oct   /   backtest", gold),
        (397, "23 Nov   /   forecast", teal),
    ]:
        txt(x, 401, label, 9, color, True)
    table(
        429,
        ["Model", "MAE", "RMSE", "WAPE %", "Error p90"],
        [
            [r.model, num(r.mae), num(r.rmse), num(r.wape), num(r.radius)]
            for r in score.itertuples()
        ],
        [174, 75, 80, 91, 91],
        21,
    )
    para(
        581,
        f"Train through days 14, 21 and 28 and score 28 days. Overlap and model selection without a holdout can flatter MAE. City winners differ. In overlapping 14-day checks after days 28, 35 and 42, network MAE was {errors('14-day mean')} for the 14-day mean versus {errors('Last day')} for Last day. Treat this as sensitivity only.",
    )
    para(
        656,
        f"Shading is a daily planning range of plus or minus {best.radius:.0f} orders, based on the 90th percentile absolute backtest error. It is neither a calibrated coverage guarantee nor an interval for the 28-day sum. Only eight weeks inform weekday effects.",
    )
    para(
        734,
        "City outlook    /    "
        + "     ".join(f"{k} {v:,.0f}" for k, v in predicted.items()),
        size=9.6,
        col=teal,
        b=True,
    )
    finish()


def guide():
    start(
        "07    /    Review",
        "Reproduce the decision",
        "Evidence map   /   Code paths are relative to the repository root",
    )
    heading(150, "Dashboard review path")
    para(
        173,
        "Overview starts at Night. Switch from Bengaluru to Hyderabad and drill to an enabled store. In Unit economics check how the per-order fixed expense changes. Clear partial-hour and arm filters when evaluating whole shifts. The Experiment lab always retains both randomized groups.",
    )
    para(
        253,
        "Customers separates buyer cohorts from randomized spillover. Forecast & scenarios distinguishes future demand from a hypothetical eight-week replay. Quality & answers carries the query behind each result. Ask the data matches supported questions to fixed calculations without a model or API key.",
    )
    panel(
        335,
        "AI JUDGMENT   /   A REAL FAILED ASSUMPTION",
        "The initial memo used the mixed fee policy to judge cities. An AI audit flagged this. A raw-file replay confirmed that Bengaluru changes sign with paid behaviour. The revised decision uses city arm means including zero buyers and charges the full schedule. See AI_USAGE_LOG.md.",
        100,
    )
    heading(476, "Two implementations with shared assumptions")
    para(
        498,
        "Run python -m src.ingestion, then src.build, src.experiment, src.forecast and src.report as separate modules. Run python -m pytest -q. The build reads raw CSVs through DuckDB and again with pandas. The second path uses explicit time offsets, parent keys and enabled-store counts. It checks unrounded answers before export.",
    )
    para(
        586,
        "The following pages reproduce all 12 queries. Run each against data/processed/night.duckdb after building. The CSV and JSON include the question, window, unit, pandas result and status. Agreement between implementations cannot resolve ambiguity in an external grading key.",
    )
    heading(675, "Boundaries")
    para(
        698,
        "Only aggregate results are packaged for publication. No individual histories, sign-in credentials or source files are required by the public app. Verify public access separately before submitting. No conclusion here assumes repeat behavior after the experiment ends.",
    )
    finish()


def appendix():
    for source, label in [
        ("cleaning", "Events and delivered orders"),
        ("economics", "Store costs and contribution"),
    ]:
        start(
            "Appendix    /    Step 0",
            label,
            f"sql/{source}.sql   /   Use a fresh DuckDB session at the project root. Run cleaning, then economics, then Q1-Q12.",
        )
        y = 148
        for row in Path(f"sql/{source}.sql").read_text().splitlines():
            for ln in simpleSplit(row, "Courier", 8.25, 504) or [""]:
                txt(42, y, ln, 8.25, navy, font="Courier")
                y += 11
        assert y < 794, (source, y)
        finish()
    for i, j in [(0, 4), (4, 8), (8, 12)]:
        start(
            f"Appendix    /    Q{i + 1:02} - Q{j:02}",
            "Official answers and SQL",
            "INR unless labelled   /   orders is the cleaned delivery table produced in Step 0. All answers checked in pandas.",
        )
        y = 144
        for r in ans.iloc[i:j].itertuples():
            y = para(
                y,
                f"{r.number:02}    " + r.question.replace("**", "").replace("`", ""),
                size=10,
                step=12,
                col=navy,
                b=True,
            )
            y = para(
                y + 4,
                r.answer + "   (" + r.unit + ")",
                size=10,
                step=12,
                col=teal,
                b=True,
            )
            y = para(y + 4, r.definition + ". " + r.interpretation, size=9.1, step=12)
            lines = [
                s
                for row in r.sql.splitlines()
                for s in simpleSplit(row, "Courier", 9.1, 490)
            ]
            box(42, y, 511, len(lines) * 11 + 13, light)
            for ln in lines:
                txt(50, y + 12, ln, 9.1, navy, font="Courier")
                y += 11
            y += 43
        assert y < 817, (page, y)
        if i == 4:
            p = csv("promises").set_index("night")
            panel(
                665,
                "SERVICE CHECK   /   A DIFFERENT THRESHOLD CHANGES THE STORY",
                f"Night promises allow {p.loc[True, 'promised_minutes']:.0f} minutes and daytime promises allow {p.loc[False, 'promised_minutes']:.0f}. Only {p.loc[True, 'within_ten_pct']:.2f}% of night deliveries take at most ten minutes, against {p.loc[False, 'within_ten_pct']:.2f}% by day. Q5 measures promise adherence. The higher night percentage does not mean faster delivery.",
                105,
            )
        if i == 0:
            overlap = csv("overlap").iloc[0]
            panel(
                610,
                "HOW TO READ THE COUNTS",
                f"Q1 covers 16 weeks. Q2 to Q9 and Q12 use the last eight weeks. Corrections overlap removals. For example, {overlap.both_city_and_utc:,.0f} raw rows need both city and clock normalization. Night orders start at midnight and exclude 04:00 IST.",
                96,
            )
        if i == 8:
            panel(
                660,
                "TWO DENOMINATORS",
                f"Q8 conditions on customers with a night purchase. Q12 includes all assigned customers, including {diag.zero_night:,.0f} who made no night purchase. In Q12 the night and launch tests stay inside the join to retain those customers.",
                90,
            )
        finish()


def render(memo_only=False):
    global c, page
    page = 0
    c = Canvas(
        str(root / ("CFO_memo.pdf" if memo_only else "Night_Owl.pdf")),
        pagesize=A4,
        invariant=1,
    )
    c.setTitle(
        "Zippto Night Owl | "
        + ("CFO decision memo" if memo_only else "Profitability and growth")
    )
    c.setAuthor("Night Owl Analytics")
    memo()
    if not memo_only:
        for fn in [
            audit,
            economics,
            geography,
            experiment,
            customers,
            demand,
            guide,
            appendix,
        ]:
            fn()
    c.save()


if __name__ == "__main__":
    render(True)
    render()
