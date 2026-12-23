# Olist Executive BI Warehouse

An end-to-end business intelligence project that turns raw Brazilian ecommerce transactions into reconciled, dimensional SQL marts and an executive dashboard. Runs entirely on a CPU.

## Quick start
Python 3.12 is recommended.
```bash
python -m pip install -r requirements.txt
python pipeline.py
python -m unittest discover -v
streamlit run app.py
```
The default pipeline generates deterministic synthetic data for testing. Launching the app without running the pipeline displays the committed **real historical aggregate snapshot** in reports/report.json. Running the pipeline enables live state, month and order-category filters.

## Real data
Download [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and extract the original CSV files into a local folder.
```bash
python pipeline.py --input-dir /path/to/olist --output output
```
Raw source files are not redistributed. The snapshot was computed from the real dataset.

## Architecture and warehouse
CSV → validated Python ingestion → raw schema → dbt staging → customer/product dimensions and item/order facts → aggregate evidence → Streamlit.
The local warehouse is DuckDB. PostgreSQL is an alternative dbt target:
```bash
# Set PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE for a disposable database.
python pipeline.py --target postgres --input-dir /path/to/olist --output postgres-output
```
Use a dedicated database: ingestion replaces raw tables. The PostgreSQL target is provided for integration; the local dashboard reads DuckDB or the portable JSON snapshot. Exported CSV marts can also be imported into Power BI or Tableau; no proprietary dashboard file is included.

## Historical findings
- 96,478 delivered orders, BRL 13,221,498.11 item gross merchandise value (GMV).
- Mean delivery time 12.50 days; 6.77% late against estimated delivery date.
- 3.00% of observed delivered-order buyers made multiple delivered orders.
- Prioritize high-volume/high-lateness states, then investigate fulfillment capacity and repeat purchase drivers. These are hypotheses, not causal findings.

GMV excludes delivery freight, undelivered orders and payment instalments; it is not profit. Repeat buyers are distinct customers with at least two delivered orders in scope. Category order counts are not additive across categories. Filtered order-category metrics include all lines in qualifying orders; charts retain full-dataset context.

## Verification
dbt build creates five models and executes 17 schema/data checks including relationship, uniqueness, nonnegative and reconciliation tests. Python tests reconcile raw/mart data, aggregate outputs and Streamlit filter interactions. Real-data dbt build and deterministic demo both passed locally. GitHub Actions runs the demo and Python tests automatically. Real aggregate evidence is included; no customer identifiers or database files are shipped.
