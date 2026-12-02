
"""Generate and validate NexaMart synthetic order items."""

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import sys

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.generation_config import (
    RANDOM_SEED,
    MIN_EXPECTED_ORDER_ITEMS,
)

DATA_DIR = PROJECT_ROOT / "Data"
ORDERS_FILE = DATA_DIR / "orders.csv"
CUSTOMERS_FILE = DATA_DIR / "customers.csv"
PRODUCTS_FILE = DATA_DIR / "products.csv"
OUTPUT_FILE = DATA_DIR / "order_items.csv"

EXPECTED_COLUMNS = [
    "Order_Item_ID",
    "Order_ID",
    "Product_ID",
    "Quantity",
    "Unit_Price_USD",
    "Discount_Pct",
    "Unit_Cost_USD",
]


def money(value):
    """Round financial values to USD cents."""
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def main():
    for file_path in [
        ORDERS_FILE,
        CUSTOMERS_FILE,
        PRODUCTS_FILE,
    ]:
        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required file missing: {file_path.name}"
            )

    orders = pd.read_csv(
        ORDERS_FILE,
        parse_dates=["Order_Date"],
    )
    customers = pd.read_csv(CUSTOMERS_FILE)
    products = pd.read_csv(
        PRODUCTS_FILE,
        parse_dates=["Launch_Date"],
    )

    rng = np.random.default_rng(RANDOM_SEED + 404)

    if not orders["Order_ID"].is_unique:
        raise ValueError("Duplicate Order IDs.")

    if not products["Product_ID"].is_unique:
        raise ValueError("Duplicate Product IDs.")

    customer_lookup = customers.set_index(
        "Customer_ID"
    )[
        ["Customer_Type", "Customer_Segment"]
    ].to_dict("index")

    # Product popularity is heavy-tailed rather than uniform.
    # Some products are naturally more popular.
    product_popularity = rng.lognormal(
        mean=0.0,
        sigma=1.05,
        size=len(products),
    )

    product_ids = products["Product_ID"].to_numpy()
    product_launch_dates = products[
        "Launch_Date"
    ].to_numpy()

    product_prices = products[
        "List_Price_USD"
    ].to_numpy(dtype=float)

    product_costs = products[
        "Standard_Unit_Cost_USD"
    ].to_numpy(dtype=float)

    product_categories = products[
        "Category"
    ].to_numpy()

    # Demand preferences by customer type.
    b2b_category_weights = {
        "Electronics": 1.05,
        "Office Supplies": 1.35,
        "Furniture": 0.85,
        "Business Equipment": 1.25,
    }

    b2c_category_weights = {
        "Electronics": 1.35,
        "Office Supplies": 1.05,
        "Furniture": 1.15,
        "Business Equipment": 0.65,
    }

    records = []
    item_number = 1

    # Customer-specific category preferences create
    # repeatable purchasing behavior across orders.
    customer_category_preferences = {}

    for customer_id, customer in customer_lookup.items():
        if customer["Customer_Type"] == "B2B":
            base = b2b_category_weights
        else:
            base = b2c_category_weights

        categories = list(base)

        preferences = rng.dirichlet(
            np.array(
                [base[category] for category in categories]
            ) * 3.0
        )

        customer_category_preferences[
            customer_id
        ] = dict(zip(categories, preferences))

    for order in orders.itertuples(index=False):
        customer = customer_lookup[order.Customer_ID]

        is_b2b = customer["Customer_Type"] == "B2B"
        segment = customer["Customer_Segment"]

        # Order line count varies by customer segment.
        if is_b2b:
            mean_lines = {
                "SMB": 2.8,
                "Mid-Market": 4.2,
                "Enterprise": 6.0,
            }[segment]
        else:
            mean_lines = 2.1

        # Positive line count, with a natural right tail.
        line_count = max(
            1,
            int(rng.poisson(mean_lines - 1) + 1),
        )

        order_date = np.datetime64(
            order.Order_Date
        )

        eligible_mask = (
            product_launch_dates <= order_date
        )

        eligible_indices = np.flatnonzero(
            eligible_mask
        )

        if len(eligible_indices) == 0:
            raise ValueError(
                f"No eligible products for {order.Order_ID}"
            )

        line_count = min(
            line_count,
            len(eligible_indices),
        )

        customer_preferences = (
            customer_category_preferences[
                order.Customer_ID
            ]
        )

        weights = np.array([
            product_popularity[index]
            * customer_preferences[
                product_categories[index]
            ]
            for index in eligible_indices
        ])

        weights = weights / weights.sum()

        selected_indices = rng.choice(
            eligible_indices,
            size=line_count,
            replace=False,
            p=weights,
        )

        for product_index in selected_indices:
            category = product_categories[
                product_index
            ]

            if is_b2b:
                quantity_mean = {
                    "SMB": 3.5,
                    "Mid-Market": 6.0,
                    "Enterprise": 10.0,
                }[segment]
            else:
                quantity_mean = 1.3

            # High-ticket products tend to have
            # smaller order quantities.
            if category in [
                "Furniture",
                "Business Equipment",
            ]:
                quantity_mean *= 0.55

            quantity = max(
                1,
                int(rng.poisson(quantity_mean)),
            )

            # Historical selling price is derived from
            # catalog reference price with transaction-
            # time commercial variation.
            year_offset = (
                order.Order_Date.year - 2023
            )

            price_factor = (
                0.94
                + 0.025 * year_offset
                + rng.normal(0.0, 0.035)
            )

            unit_price = money(
                max(
                    0.01,
                    product_prices[product_index]
                    * price_factor,
                )
            )

            # B2B customers tend to receive
            # larger negotiated discounts.
            if is_b2b:
                discount_rate = float(
                    rng.beta(2.0, 10.0)
                )
                discount_cap = 0.35
            else:
                discount_rate = float(
                    rng.beta(1.4, 15.0)
                )
                discount_cap = 0.25

            discount_rate = min(
                discount_rate,
                discount_cap,
            )

            # Discount_Pct stored as percentage points,
            # e.g. 12.50 means 12.50%.
            discount_pct = money(
                discount_rate * 100
            )

            # Historical cost variation, independently
            # affected by product and transaction period.
            cost_factor = (
                0.93
                + 0.025 * year_offset
                + rng.normal(0.0, 0.025)
            )

            unit_cost = money(
                max(
                    0.01,
                    product_costs[product_index]
                    * cost_factor,
                )
            )

            records.append({
                "Order_Item_ID": (
                    f"ITM-{item_number:08d}"
                ),
                "Order_ID": order.Order_ID,
                "Product_ID": product_ids[
                    product_index
                ],
                "Quantity": quantity,
                "Unit_Price_USD": unit_price,
                "Discount_Pct": discount_pct,
                "Unit_Cost_USD": unit_cost,
            })

            item_number += 1

    items = pd.DataFrame(
        records,
        columns=EXPECTED_COLUMNS,
    )

    if len(items) < MIN_EXPECTED_ORDER_ITEMS:
        raise ValueError(
            "Order item count below expected scale."
        )

    if not items["Order_Item_ID"].is_unique:
        raise ValueError("Duplicate Order_Item_ID.")

    if items["Order_Item_ID"].isna().any():
        raise ValueError("Missing Order_Item_ID.")

    if items[EXPECTED_COLUMNS].isna().any().any():
        raise ValueError("Missing order item values.")

    if not items["Order_ID"].isin(
        orders["Order_ID"]
    ).all():
        raise ValueError("Invalid Order_ID foreign key.")

    if not items["Product_ID"].isin(
        products["Product_ID"]
    ).all():
        raise ValueError("Invalid Product_ID foreign key.")

    if (
        items.duplicated(
            subset=["Order_ID", "Product_ID"]
        ).any()
    ):
        raise ValueError(
            "Duplicate product within an order."
        )

    if not (items["Quantity"] > 0).all():
        raise ValueError("Invalid item quantity.")

    if not (
        (items["Unit_Price_USD"] > 0)
        & (items["Unit_Cost_USD"] > 0)
    ).all():
        raise ValueError("Invalid prices or costs.")

    if not items["Discount_Pct"].between(
        0, 35
    ).all():
        raise ValueError("Invalid discount percentage.")

    # Validate historical product availability.
    item_order_dates = items["Order_ID"].map(
        orders.set_index("Order_ID")["Order_Date"]
    )

    item_launch_dates = items["Product_ID"].map(
        products.set_index("Product_ID")["Launch_Date"]
    )

    if (
        item_order_dates < item_launch_dates
    ).any():
        raise ValueError(
            "Product sold before launch date."
        )

    # Every order must have at least one item.
    if items["Order_ID"].nunique() != len(orders):
        raise ValueError(
            "Some orders have no order items."
        )

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    items.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
    )

    print("\nNexaMart Order_Items Table")
    print(items.head(10).to_string(index=False))

    print(f"\nTotal Order Items: {len(items):,}")
    print(f"Total Orders: {len(orders):,}")

    print(
        "Average Lines per Order:",
        round(len(items) / len(orders), 2),
    )

    print(
        "Unique Products Sold:",
        items["Product_ID"].nunique(),
    )

    print("Order Item Primary Key Validation: PASSED")
    print("Orders Foreign Key Validation: PASSED")
    print("Products Foreign Key Validation: PASSED")
    print("Product Launch Date Validation: PASSED")
    print("Order Coverage Validation: PASSED")
    print(f"CSV Saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
