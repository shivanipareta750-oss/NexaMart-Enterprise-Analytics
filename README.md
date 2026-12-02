# NexaMart Enterprise Analytics

A portfolio project using synthetic sales data for January 2023–December 2025.
Python generates the data, Snowflake SQL provides analytical views,
and Power BI presents sales performance and target achievement.

## Technology Stack
- Python: Pandas, NumPy
- Snowflake and SQL
- Power BI Desktop, Power Query and DAX

## Report Pages
- Sales Overview: revenue after completed refunds, orders,
  customers, gross profit, monthly trends and regional/category performance.
- Sales vs Target: actual revenue, target revenue, variance
  and target achievement.
- Data Validation: monthly revenue and refund reconciliation.

## Key Results
| Metric | Value |
|---|---:|
| Revenue before refunds | $377,508,360.77 |
| Completed refunds | $7,126,300.29 |
| Revenue after refunds | $370,382,060.48 |
| Orders | 91,882 |
| Customers | 7,537 |
| Gross profit | $98,164,013.81 |
| Target revenue | $621,162,309.42 |
| Target achievement | 60.77% |

Sales vs Target uses revenue before refunds.
Gross profit is reported separately and is not adjusted for refunds.

## Project Files
- src/: Python data-generation scripts
- config/generation_config.py: synthetic-data settings
- validation/: order-item checks and profitability analysis
- SQL/: analytical view definitions and validation SQL
- Data/: generated CSV data
- NexaMart_Enterprise_Dashboard_Final.pbix: Power BI report
- requirements.txt: Python dependencies

## Validation
Power BI KPI totals were compared with Snowflake query results.
Python scripts provide checks for identifiers, missing values,
relationships and financial calculations, plus profitability diagnostics.

## Viewing the Report
Download the PBIX file and open it in Power BI Desktop.
Refreshing the report requires access to the corresponding Snowflake
objects and your own connection credentials.

The SQL view definitions depend on underlying source tables;
they are not a complete database setup script.

## Data
This project uses synthetic data for learning and portfolio demonstration.

## Dashboard Preview

![Sales Overview](Screenshots/sales_overview.png)

![Sales vs Target](Screenshots/sales_vs_target.png)