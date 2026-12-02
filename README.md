# NexaMart Enterprise Analytics
### Sales Performance, Returns and Target Analysis

A portfolio analytics project built using **Python, Snowflake SQL and Power BI**. It uses synthetic enterprise data from **January 2023 to December 2025** to analyse sales, refunds, profitability, customer activity and target achievement.

The project covers data generation, analytical SQL views, Power BI modeling, DAX calculations and KPI reconciliation.

## Business Objectives

- Track revenue, orders, customers and gross profit.
- Understand monthly sales trends.
- Compare performance across regions and product categories.
- Measure the impact of completed refunds.
- Compare actual revenue against planned sales targets.
- Validate report totals against Snowflake query results.

## Technology Stack

| Technology | Role in the Project |
|---|---|
| Python | Synthetic data generation and validation scripts |
| Pandas | CSV processing, joins, aggregations and profitability analysis |
| NumPy | Seeded random data generation and numerical operations |
| Snowflake | Business-data storage and analytical querying |
| SQL | Reporting views, aggregations and KPI reconciliation |
| Power Query / Snowflake Connector | Connecting Power BI to Snowflake views |
| Power BI Desktop | Data modeling and interactive report development |
| DAX | KPI measures and calculated calendar table |
| GitHub | Code, documentation and dashboard presentation |

## Data Scope

| Attribute | Details |
|---|---|
| Data type | Synthetic business data |
| Period | January 2023–December 2025 |
| Currency | USD |
| Regions | Asia Pacific, Europe, Latin America and North America |
| Business entities | Customers, products, orders, order items, returns, geography, sales channels and targets |
| Sales-target grain | Month and region |
| Revenue recognition | Completed orders |
| Refund deduction | Completed returns |

The data is generated for learning and portfolio demonstration and does not represent a real company’s performance.

## Project Workflow

1. Generate related business datasets using Python.
2. Save generated datasets as CSV files.
3. Load the datasets into Snowflake.
4. Create SQL analytical views for reporting.
5. Connect Power BI to the Snowflake views.
6. Build relationships, a calendar table and DAX measures.
7. Develop interactive reports.
8. Reconcile Power BI KPI totals with SQL query results.

## Python Data Generation

The `src/` folder contains nine generation scripts:

| Script | Purpose |
|---|---|
| `generate_customers.py` | Customer records |
| `generate_geography.py` | Geographic reference data |
| `generate_orders.py` | Order records |
| `generate_order_items.py` | Product-level order lines |
| `generate_products.py` | Product records |
| `generate_regions.py` | Regional reference data |
| `generate_returns.py` | Return and refund records |
| `generate_sales_channels.py` | Sales-channel reference data |
| `generate_sales_targets.py` | Regional monthly sales targets |

`config/generation_config.py` centralises the date range, random seed, currency precision and business settings.

Sales targets are planned independently of actual transaction outcomes.

## Snowflake Analytical Views

| View | Purpose |
|---|---|
| `VW_SALES_FINANCIALS` | Completed-order line revenue, discounts, cost and gross profit |
| `VW_SALES_MASTER` | Transaction-level sales analysis with business dimensions |
| `VW_RETURNS` | Returns and refund reporting |
| `VW_MONTHLY_SALES_KPI` | Monthly sales KPI reporting |
| `VW_SALES_VS_TARGET` | Regional and monthly actual-versus-target analysis |

The `SQL/` folder contains exported view definitions and a sales-versus-target validation query.

## Power BI Reports

### Sales Overview

Provides an overall sales summary through:

- Revenue after completed refunds.
- Distinct order and customer counts.
- Gross profit.
- Monthly revenue trend.
- Revenue by region and product category.
- Year, category and region slicers.

### Sales vs Target

Evaluates sales delivery against planned targets through:

- Actual revenue and target revenue.
- Revenue variance and target achievement percentage.
- Regional actual-versus-target column chart.
- Regional detail table.
- Date and region slicers.

### Data Validation

Contains a monthly reconciliation table showing:

- Revenue before refunds.
- Completed refund amount.
- Revenue after refunds.

## Data Modeling and DAX

A calculated `DimDate` table supports date filtering and chronological month sorting. Relationships connect relevant sales and returns data for report analysis.

| Measure | Calculation |
|---|---|
| Total Net Revenue | Sum of source `NET_REVENUE_USD` |
| Total Refund Amount | Refund sum filtered to `Completed` returns |
| Final Net Revenue | Total Net Revenue − Total Refund Amount |
| Total Orders | Distinct order IDs |
| Total Customers | Distinct customer IDs |
| Total Gross Profit | Sum of source gross profit |
| Actual Revenue | Sum of actual revenue in the target-analysis view |
| Target Revenue | Sum of planned target revenue |
| Revenue Variance | Actual Revenue − Target Revenue |
| Target Achievement % | Actual Revenue ÷ Target Revenue |

### Calculation Notes

- Sales Overview revenue charts use **Final Net Revenue**.
- Sales vs Target uses revenue **before the separate refund deduction**.
- Gross profit is reported from the sales view and is not adjusted for refunds.
- Monthly refund analysis follows the associated original sale.
- Distinct order and customer counts should not be added across months.
- Dashboard cards and chart labels use rounded display values.

## Validation Approach

### Python Checks Included

`validation/validate_all_tables.py` checks all nine generated CSV datasets:

- Required columns, primary keys, duplicate rows and missing values.
- All nine foreign-key relationships and dimension business rules.
- Order dates, customer acquisition and product availability.
- Positive quantities, price inputs and completed-order revenue.
- Revenue, discounts, cost and gross profit using Decimal arithmetic.
- Return windows, quantities, refund amounts and snapshot cutoffs.
- Complete target coverage: 36 months × 4 regions.

The full generation sequence and audit were executed successfully. See [validation results](docs/validation_results.txt). Negative-profit lines and refund-processing SLA breaches are reported as business diagnostics; they do not fail the data-quality audit.

### Dashboard Reconciliation Performed

- Compared sales revenue, orders, customers and gross profit with Snowflake SQL results.
- Compared completed refunds with the returns view.
- Reconciled revenue before and after refunds.
- Compared actual revenue, targets, variance and achievement with SQL results.
- Cross-checked 2024 revenue between report pages.
- Tested year, category and region filtering.

These checks cover the stated KPI comparisons, rather than an exhaustive audit of every transaction and filter combination.

## Validated Full-Period Results

| KPI | Value |
|---|---:|
| Revenue before refunds | $377,508,360.77 |
| Completed refunds | $7,126,300.29 |
| Revenue after refunds | $370,382,060.48 |
| Distinct orders | 91,882 |
| Distinct customers | 7,537 |
| Gross profit | $98,164,013.81 |
| Target revenue | $621,162,309.42 |
| Revenue variance | −$243,653,948.65 |
| Target achievement | 60.77% |

## Key Findings

- Revenue after completed refunds totalled **$370.38M**.
- Actual revenue achieved **60.77%** of the **$621.16M** target.
- The overall revenue shortfall against target was **$243.65M**.
- Asia Pacific exceeded its target with **144.54% achievement**.
- North America achieved **32.77%** of its target.
- Business Equipment generated approximately **$158.43M** in revenue after refunds, the highest among the displayed categories.

These findings describe the synthetic dataset.

## Repository Structure

| Path | Contents |
|---|---|
| `src/` | Python data-generation scripts |
| `config/generation_config.py` | Shared generation settings |
| `validation/` | Comprehensive source-data and financial audit |
| `SQL/` | Analytical view definitions and validation SQL |
| `Screenshots/` | Report screenshots |
| `NexaMart_Enterprise_Dashboard_Final.pbix` | Final Power BI report |
| `requirements.txt` | Python dependencies |
| `.gitignore` | Environment and temporary-file exclusions |
| `README.md` | Project documentation |

Generated CSV inputs are stored locally in `Data/`; check their availability before running validation.

## How to Use

### View the Dashboard

1. Download `NexaMart_Enterprise_Dashboard_Final.pbix`.
2. Open it in Power BI Desktop.
3. Explore the report pages and slicers.
4. Configure your own Snowflake connection to refresh the data.

GitHub displays report screenshots; it does not run the interactive PBIX file.

### Generate Data and Run Validation

From the project root, install dependencies and run the scripts in this order:

```bash
python -m pip install -r requirements.txt
python src/generate_regions.py
python src/generate_geography.py
python src/generate_sales_channels.py
python src/generate_products.py
python src/generate_customers.py
python src/generate_orders.py
python src/generate_order_items.py
python src/generate_returns.py
python src/generate_sales_targets.py
python validation/validate_all_tables.py
```

The generators create `Data/` locally. Do not use alphabetical execution order because scripts depend on earlier CSV outputs. Use the supplied configuration to reproduce the documented results.

### Snowflake Setup

1. Create database `NEXAMART_DB` with `RAW` and `ANALYTICS` schemas.
2. Create the nine source tables in `RAW`, matching generated CSV headers and appropriate date, numeric and text types; load each corresponding CSV.
3. Select `NEXAMART_DB.ANALYTICS` as the worksheet context.
4. Run view scripts in order: `00_sales_financials_view.sql`, `01_sales_master_view.sql`, `02_returns_view.sql`, `03_sales_vs_target_view.sql`, then `04_monthly_sales_kpi_view.sql`.
5. Run `SQL/sales_vs_target_validation.sql` to reconcile target totals.
6. Update the Power BI Snowflake server and warehouse settings and sign in with your own account before refreshing.

The repository includes analytical views; source-table DDL and an automated Snowflake loading pipeline are not included.

## Scope and Limitations

- The project uses synthetic data.
- SQL view definitions require underlying source tables and data loading.
- Python generation and the source-data audit were executed successfully; Snowflake setup and Power BI refresh require your own environment.
- Automated refresh, deployment pipelines and row-level security are outside the documented implementation.
- Refreshing the Power BI report requires access to the corresponding Snowflake objects.

## Dashboard Screenshots

### Sales Overview

![Sales Overview](Screenshots/sales_overview.png.PNG)

### Sales vs Target

![Sales vs Target](Screenshots/sales_vs_target.png)

