
"""Generate and validate NexaMart synthetic orders."""

from pathlib import Path
import sys

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.generation_config import (
    RANDOM_SEED,
    START_DATE,
    END_DATE,
)

DATA_DIR = PROJECT_ROOT / "Data"
CUSTOMERS_FILE = DATA_DIR / "customers.csv"
GEOGRAPHY_FILE = DATA_DIR / "geography.csv"
CHANNELS_FILE = DATA_DIR / "sales_channels.csv"
OUTPUT_FILE = DATA_DIR / "orders.csv"

EXPECTED_COLUMNS = [
    "Order_ID",
    "Customer_ID",
    "Order_Date",
    "Channel_ID",
    "Order_Status",
    "Shipping_Country_ID",
]


def main():
    for path in [
        CUSTOMERS_FILE,
        GEOGRAPHY_FILE,
        CHANNELS_FILE,
    ]:
        if not path.is_file():
            raise FileNotFoundError(
                f"Required source missing: {path.name}"
            )

    customers = pd.read_csv(
        CUSTOMERS_FILE,
        parse_dates=["Acquisition_Date"],
    )
    geography = pd.read_csv(GEOGRAPHY_FILE)
    channels = pd.read_csv(CHANNELS_FILE)

    rng = np.random.default_rng(RANDOM_SEED + 303)

    country_ids = geography["Country_ID"].tolist()
    channel_lookup = dict(
        zip(channels["Channel_Name"], channels["Channel_ID"])
    )

    required_channels = {
        "Company Website",
        "Online Marketplace",
        "Direct Sales Team",
        "Distributor / Partner",
    }

    if not required_channels.issubset(channel_lookup):
        raise ValueError("Missing required sales channels.")

    # Country-specific demand environment.
    country_demand = {
        country: float(rng.lognormal(0, 0.20))
        for country in country_ids
    }

    # Stable customer-level purchasing propensity.
    customer_propensity = {
        row.Customer_ID: float(
            rng.lognormal(
                mean=0.0,
                sigma=0.75 if row.Customer_Type == "B2B" else 0.60,
            )
        )
        for row in customers.itertuples()
    }

    # Monthly seasonal demand multipliers.
    seasonal_factors = {
        1: 0.91,
        2: 0.94,
        3: 1.05,
        4: 0.98,
        5: 1.01,
        6: 1.02,
        7: 0.96,
        8: 1.00,
        9: 1.07,
        10: 1.09,
        11: 1.18,
        12: 1.13,
    }

    # Smooth structural trend, but not fixed annual growth.
    monthly_periods = pd.period_range(
        START_DATE,
        END_DATE,
        freq="M",
    )

    monthly_market_shocks = rng.normal(
        loc=0.0,
        scale=0.065,
        size=len(monthly_periods),
    )

    # Correlated monthly shocks.
    for i in range(1, len(monthly_market_shocks)):
        monthly_market_shocks[i] = (
            0.55 * monthly_market_shocks[i - 1]
            + 0.45 * monthly_market_shocks[i]
        )

    records = []
    order_number = 1

    for month_index, month in enumerate(monthly_periods):
        month_start = max(
            month.start_time,
            pd.Timestamp(START_DATE),
        )

        month_end = min(
            month.end_time.normalize(),
            pd.Timestamp(END_DATE),
        )

        eligible = customers.loc[
            customers["Acquisition_Date"] <= month_end
        ].copy()

        if eligible.empty:
            continue

        month_days = (
            month_end - month_start
        ).days + 1

        # Market environment evolves gradually.
        trend = np.exp(0.008 * month_index)

        season = seasonal_factors[month.month]

        shock = np.exp(monthly_market_shocks[month_index])

        for customer in eligible.itertuples():
            first_eligible_day = max(
                month_start,
                customer.Acquisition_Date,
            )

            available_days = (
                month_end - first_eligible_day
            ).days + 1

            if available_days <= 0:
                continue

            availability_fraction = (
                available_days / month_days
            )

            # B2B customers tend to place fewer but larger
            # orders. Order size will be handled later.
            base_rate = (
                0.34
                if customer.Customer_Type == "B2B"
                else 0.23
            )

            if customer.Customer_Type == "B2B":
                segment_multiplier = {
                    "SMB": 0.85,
                    "Mid-Market": 1.15,
                    "Enterprise": 1.45,
                }[customer.Customer_Segment]
            else:
                segment_multiplier = 1.0

            expected_orders = (
                base_rate
                * segment_multiplier
                * customer_propensity[customer.Customer_ID]
                * country_demand[customer.Country_ID]
                * trend
                * season
                * shock
                * availability_fraction
            )

            # Gamma-Poisson mixture creates natural
            # variability and occasional heavy buyers.
            random_intensity = rng.gamma(
                shape=3.0,
                scale=expected_orders / 3.0,
            )

            order_count = int(
                rng.poisson(random_intensity)
            )

            if order_count == 0:
                continue

            for _ in range(order_count):
                day_offset = int(
                    rng.integers(0, available_days)
                )

                order_date = (
                    first_eligible_day
                    + pd.Timedelta(days=day_offset)
                )

                if customer.Customer_Type == "B2B":
                    channel_names = [
                        "Company Website",
                        "Online Marketplace",
                        "Direct Sales Team",
                        "Distributor / Partner",
                    ]

                    channel_probabilities = [
                        0.15, 0.10, 0.48, 0.27
                    ]
                else:
                    channel_names = [
                        "Company Website",
                        "Online Marketplace",
                        "Direct Sales Team",
                        "Distributor / Partner",
                    ]

                    channel_probabilities = [
                        0.53, 0.38, 0.05, 0.04
                    ]

                channel_name = str(
                    rng.choice(
                        channel_names,
                        p=channel_probabilities,
                    )
                )

                # Most orders ship domestically, but some
                # legitimate cross-border shipments occur.
                if rng.random() < 0.965:
                    shipping_country = customer.Country_ID
                else:
                    other_countries = [
                        country for country in country_ids
                        if country != customer.Country_ID
                    ]

                    shipping_country = str(
                        rng.choice(other_countries)
                    )

                # Status is a snapshot as of END_DATE.
                days_until_snapshot = (
                    pd.Timestamp(END_DATE) - order_date
                ).days

                if days_until_snapshot <= 10:
                    status_probs = [0.82, 0.07, 0.11]
                elif days_until_snapshot <= 30:
                    status_probs = [0.93, 0.05, 0.02]
                else:
                    status_probs = [0.955, 0.045, 0.0]

                order_status = str(
                    rng.choice(
                        ["Completed", "Cancelled", "Pending"],
                        p=status_probs,
                    )
                )

                records.append({
                    "Order_ID": f"ORD-{order_number:07d}",
                    "Customer_ID": customer.Customer_ID,
                    "Order_Date": order_date.date().isoformat(),
                    "Channel_ID": channel_lookup[channel_name],
                    "Order_Status": order_status,
                    "Shipping_Country_ID": shipping_country,
                })

                order_number += 1

    orders = pd.DataFrame(
        records,
        columns=EXPECTED_COLUMNS,
    )

    if orders.empty:
        raise ValueError("No orders generated.")

    if not orders["Order_ID"].is_unique:
        raise ValueError("Duplicate Order_ID.")

    if orders[EXPECTED_COLUMNS].isna().any().any():
        raise ValueError("Missing required order values.")

    if not orders["Customer_ID"].isin(
        customers["Customer_ID"]
    ).all():
        raise ValueError("Invalid Customer_ID foreign key.")

    if not orders["Channel_ID"].isin(
        channels["Channel_ID"]
    ).all():
        raise ValueError("Invalid Channel_ID foreign key.")

    if not orders["Shipping_Country_ID"].isin(
        geography["Country_ID"]
    ).all():
        raise ValueError("Invalid Shipping Country foreign key.")

    if not orders["Order_Status"].isin(
        ["Completed", "Cancelled", "Pending"]
    ).all():
        raise ValueError("Invalid order status.")

    order_dates = pd.to_datetime(
        orders["Order_Date"]
    )

    if not order_dates.between(
        pd.Timestamp(START_DATE),
        pd.Timestamp(END_DATE),
    ).all():
        raise ValueError("Order date outside reporting period.")

    customer_acquisition = customers.set_index(
        "Customer_ID"
    )["Acquisition_Date"]

    acquisition_for_orders = (
        orders["Customer_ID"]
        .map(customer_acquisition)
    )

    if (order_dates < acquisition_for_orders).any():
        raise ValueError(
            "Order placed before customer acquisition."
        )

    if (
        (orders["Order_Status"] == "Pending")
        & (
            order_dates
            < pd.Timestamp(END_DATE) - pd.Timedelta(days=30)
        )
    ).any():
        raise ValueError("Old pending orders detected.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    orders.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
    )

    print("\nNexaMart Orders Table")
    print(orders.head(10).to_string(index=False))

    print(f"\nTotal Orders: {len(orders):,}")

    print("\nOrders by Year:")
    print(
        pd.to_datetime(orders["Order_Date"])
        .dt.year.value_counts()
        .sort_index()
    )

    print("\nOrder Status:")
    print(orders["Order_Status"].value_counts())

    print("\nUnique Purchasing Customers:",
          orders["Customer_ID"].nunique())

    print("Orders Primary Key Validation: PASSED")
    print("Customer Foreign Key Validation: PASSED")
    print("Channel Foreign Key Validation: PASSED")
    print("Shipping Geography Validation: PASSED")
    print("Acquisition Date Validation: PASSED")
    print("Order Status Validation: PASSED")
    print(f"CSV Saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
