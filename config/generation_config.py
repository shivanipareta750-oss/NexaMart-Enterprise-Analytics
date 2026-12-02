
"""Central configuration for NexaMart synthetic enterprise data."""

from datetime import date

PROJECT_NAME = "NexaMart Enterprises"
DATASET_TYPE = "Synthetic"
CURRENCY = "USD"

START_DATE = date(2023, 1, 1)
END_DATE = date(2025, 12, 31)
SNAPSHOT_DATE = END_DATE

RANDOM_SEED = 20261105

# Dataset scale goals, not forced transaction outcomes.
TARGET_CUSTOMERS_APPROX = 8_000
TARGET_PRODUCTS_APPROX = 600
MIN_EXPECTED_ORDER_ITEMS = 90_000

# Business reference structure.
REGION_COUNT = 4
COUNTRY_COUNT = 10
SALES_CHANNEL_COUNT = 4

# Return policy and processing target.
RETURN_REQUEST_WINDOW_DAYS = 30
REFUND_PROCESSING_SLA_DAYS = 14

# Financial precision.
CURRENCY_DECIMAL_PLACES = 2

# Sales targets are planned independently of actual sales.
TARGET_GRAIN = "Month-Region"

# Recognized revenue comes from completed orders only.
REVENUE_RECOGNITION_STATUS = "Completed"
