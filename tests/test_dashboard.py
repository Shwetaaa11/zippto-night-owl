"""Drive Streamlit widgets without relying on chart screenshots."""

from streamlit.testing.v1 import AppTest

from src.metrics import cube


def test_filters():
    a = AppTest.from_file("app.py", default_timeout=60).run()
    assert not a.exception

    def choose(name, value):
        next(b for b in a.selectbox if b.label == name).set_value(value).run()
        assert not a.exception

    for label, value in [
        ("City", "Hyderabad"),
        ("Store", "SHYD01"),
        ("Hour band · IST", "00-02"),
        ("Week", 2),
        ("Experiment group", "control"),
    ]:
        choose(label, value)
    x = cube().query(
        "store_id=='SHYD01' and band=='00-02' and wk==2 and arm=='control'"
    )
    assert a.metric[0].value == f"{x.n.sum():,.0f}"
    choose("Store", "SHYD06")
    assert "No deliveries" in a.info[0].value


def test_all_pages():
    a = AppTest.from_file("app.py", default_timeout=60).run()
    for page in a.radio[0].options:
        a.radio[0].set_value(page).run()
        assert not a.exception
        if page == "Forecast & scenarios":
            before = a.metric[-1].value
            a.slider[0].set_value(25).run()
            assert a.metric[-1].value != before
        if page == "Ask the data":
            a.button[0].click().run()
            assert len(a.code) == 1 and "SELECT" in a.code[0].value
