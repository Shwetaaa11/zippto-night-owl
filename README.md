# Zippto Night Owl

Zippto lost ₹21.52 per night delivery across 29,343 orders in eight weeks. Free delivery increased night orders per assigned customer by 14.855%, but reduced contribution before store costs by ₹12.48 per customer.

[Open live dashboard](https://zippto-night-owl-shwetaaa11.streamlit.app/) · [Decision memo](reports/CFO_memo.pdf) · [Report with setup and SQL](reports/Night_Owl.pdf) · [12 verified answers](outputs/answers.md) · [City replay](outputs/city_policy.csv) · [Methods](docs/METHODS.md) · [Checks](QA_REPORT.md) · [AI log](AI_USAGE_LOG.md)

## Should Zippto keep the waiver?

Restoring the ₹25 fee could reduce the eight-week loss from ₹631,513 to ₹368,029. The estimate applies each city’s paid-group behaviour to all assigned customers and keeps the same shifts and capacity. Weekly lift fell from 36.57% to −0.03%, so the eight-week average may overstate future demand.

Keep the ₹25 fee in Bengaluru, where estimated contribution after shifts is ₹75,430. Mumbai’s estimated ₹6,086 loss is close enough to break-even to justify a four-week trial. Continue only if contribution covers shifts every week. In Hyderabad and Gurugram, check which shift costs can actually be avoided before closing stores.

![Executive overview](docs/screens/1.png)

## Run the dashboard
Use CPython 3.12 from the repository root. The dashboard reads the included aggregate tables.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

On Linux or macOS substitute .venv/bin/python for .venv\Scripts\python. For the following commands use an activated environment, or the full path to its Python. The app and analysis dependencies are pinned separately.

## Rebuild with the official release
Use the [competition ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) and [business questions](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797841249760-zippto_12_questions.txt). No archive redistribution grant appears in the supplied files. Never commit data/, credentials or private artifacts. Only the two allowlisted aggregate Parquets are tracked. The report and answer table reproduce the requested questions.

```bash
python -m pip install -r analysis-requirements.txt
python -m src.ingestion
python -m src.build
python -m src.experiment
python -m src.forecast
python -m src.report
python -m pytest -q
```

Pass a local ZIP as an optional argument to src.ingestion if offline. It verifies SHA-256 and rejects changed files. Do not use python -O, which disables assertions. Close any existing DuckDB handles before rebuilding. Start a fresh Streamlit process after exporting new tables. If a stage fails, stop and resolve it before publishing. The database is replaced only after validation. Public files are written in stages, so publish only a complete tested Git revision.

Run one answer independently after building, for example Q6.

```python
from pathlib import Path
import duckdb
with duckdb.connect("data/processed/night.duckdb", read_only=True) as db:
    print(db.sql(Path("sql/questions/q06.sql").read_text()))
```

For browser acceptance, install playwright==1.66.1 in the analysis environment. Run the app and pass its URL to `python scripts/browser_check.py http://localhost:8501`. The script targets the tested Windows Chrome installation. Adjust executable_path for another system. It saves screenshots under docs/screens. Avoid committing screenshots that contain private material. The script targets direct Streamlit servers. A hosted wrapper may require selecting the app frame.

## Dashboard guide
1. Overview opens on Night, then compare Bengaluru and Hyderabad. Clear the city for national results.
2. Inspect the per-order bridge and store-night thresholds on [Unit economics](docs/screens/2.png). The store table includes net GMV, fees, discounts, variable and allocated costs.
3. Compare weekly assignment effects in the [experiment](docs/screens/3.png) with [buyer cohorts](docs/screens/4.png). Neither chart identifies the effect of launching delivery itself.
4. Read [forecast errors](docs/screens/5.png) before moving a scenario slider. Doubling order volume may require extra capacity.
5. [Open the SQL](docs/screens/6.png) or [ask a supported question](docs/screens/7.png). Metric definitions live in [metrics.csv](outputs/metrics.csv). Store capacity and experimental context have deliberately different scopes.
 

## Deployment

Streamlit Community Cloud uses main, app.py, Python 3.12 and the pinned root requirements. No secrets or raw data are required. The complete build runs locally with the source ZIP. Run sql/cleaning.sql and sql/economics.sql in the same DuckDB session before individual queries. The SQL appendix includes both files.

Ask the data supports a fixed set of whole-network questions. It has no model dependency. Use dashboard controls for supported slices. Filtered figures retain observed allocations. Use the full city replay for a pricing decision.
