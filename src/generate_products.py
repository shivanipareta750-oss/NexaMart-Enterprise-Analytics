
"""Generate NexaMart's synthetic product master."""

from pathlib import Path
from datetime import date, timedelta

import numpy as np
import pandas as pd

from configparser import ConfigParser

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "Data"
OUTPUT_FILE = DATA_DIR / "products.csv"

# Use the approved central random seed.
import sys
sys.path.insert(0, str(PROJECT_ROOT))
from config.generation_config import (
    RANDOM_SEED,
    SNAPSHOT_DATE,
    TARGET_PRODUCTS_APPROX,
)

rng = np.random.default_rng(RANDOM_SEED + 101)

# Each subcategory has its own plausible USD list-price range.
# These are simulation assumptions, not market price claims.
CATALOG = {
    "Electronics": {
        "Laptops": (450, 2400),
        "Monitors": (110, 950),
        "Computer Accessories": (15, 320),
    },
    "Office Supplies": {
        "Paper Products": (4, 85),
        "Writing Supplies": (3, 120),
        "Desk Accessories": (8, 180),
    },
    "Furniture": {
        "Office Chairs": (90, 1200),
        "Desks": (130, 1600),
        "Storage Furniture": (70, 1100),
    },
    "Business Equipment": {
        "Printers": (130, 1900),
        "Networking Equipment": (55, 2600),
        "Conference Equipment": (100, 3200),
    },
}

# All brands are fictional.
BRANDS = {
    "Electronics": [
        "Novatek", "Voltaris", "Aurex", "Nexora"
    ],
    "Office Supplies": [
        "Papira", "Deskora", "Inkwellix", "Profolio"
    ],
    "Furniture": [
        "Furnova", "Ergenta", "Moduform", "Worknest"
    ],
    "Business Equipment": [
        "Sysvora", "Optivex", "Netaris", "Equipra"
    ],
}

EXPECTED_COLUMNS = [
    "Product_ID",
    "Product_Name",
    "Category",
    "Subcategory",
    "Brand",
    "Standard_Unit_Cost_USD",
    "List_Price_USD",
    "Launch_Date",
    "Product_Status",
]


def generate_products():
    records = []

    # Unequal catalog sizes emerge from a seeded distribution.
    categories = list(CATALOG)
    category_weights = rng.dirichlet(
        np.array([5.0, 4.5, 3.5, 3.0])
    )

    category_counts = rng.multinomial(
        TARGET_PRODUCTS_APPROX,
        category_weights,
    )

    product_number = 1
    earliest_launch = date(2019, 1, 1)
    total_launch_days = (
        SNAPSHOT_DATE - earliest_launch
    ).days

    for category, category_count in zip(
        categories, category_counts
    ):
        subcategories = list(CATALOG[category])

        subcategory_weights = rng.dirichlet(
            np.full(len(subcategories), 4.0)
        )

        subcategory_counts = rng.multinomial(
            int(category_count),
            subcategory_weights,
        )

        for subcategory, subcategory_count in zip(
            subcategories, subcategory_counts
        ):
            minimum_price, maximum_price = (
                CATALOG[category][subcategory]
            )

            for _ in range(int(subcategory_count)):
                brand = str(
                    rng.choice(BRANDS[category])
                )

                # Skewed distribution: affordable products
                # are more common than premium products.
                price_position = rng.beta(2.0, 3.5)

                list_price = round(
                    minimum_price
                    + price_position
                    * (maximum_price - minimum_price),
                    2,
                )

                # Cost is economically linked to price.
                cost_ratio = float(
                    rng.beta(8.0, 4.0)
                )

                standard_cost = round(
                    list_price * cost_ratio, 2
                )

                # Historical launch dates, including products
                # launched during the reporting period.
                launch_offset = int(
                    rng.integers(
                        0, total_launch_days + 1
                    )
                )

                launch_date = (
                    earliest_launch
                    + timedelta(days=launch_offset)
                )

                # Snapshot status, not a historical event.
                # Older products have a greater tendency
                # to be discontinued, but no fixed rate.
                product_age_years = (
                    SNAPSHOT_DATE - launch_date
                ).days / 365.25

                discontinuation_probability = (
                    0.015
                    + 0.16
                    * (
                        product_age_years
                        / (product_age_years + 4.0)
                    )
                )

                status = (
                    "Discontinued"
                    if rng.random()
                    < discontinuation_probability
                    else "Active"
                )

                product_id = (
                    f"PRD-{product_number:05d}"
                )

                product_name = (
                    f"{brand} {subcategory} "
                    f"Series {product_number:05d}"
                )

                records.append({
                    "Product_ID": product_id,
                    "Product_Name": product_name,
                    "Category": category,
                    "Subcategory": subcategory,
                    "Brand": brand,
                    "Standard_Unit_Cost_USD": standard_cost,
                    "List_Price_USD": list_price,
                    "Launch_Date": launch_date.isoformat(),
                    "Product_Status": status,
                })

                product_number += 1

    return pd.DataFrame(
        records,
        columns=EXPECTED_COLUMNS,
    )


def validate_products(df):
    if list(df.columns) != EXPECTED_COLUMNS:
        raise ValueError("Product schema mismatch.")

    if len(df) != TARGET_PRODUCTS_APPROX:
        raise ValueError("Unexpected product count.")

    if df.isna().any().any():
        raise ValueError("Missing product values.")

    for column in [
        "Product_ID",
        "Product_Name",
    ]:
        if not df[column].is_unique:
            raise ValueError(
                f"Duplicate {column} found."
            )

    if not df["Product_ID"].str.fullmatch(
        r"PRD-\d{5}"
    ).all():
        raise ValueError("Invalid Product_ID format.")

    for _, row in df.iterrows():
        category = row["Category"]
        subcategory = row["Subcategory"]

        if category not in CATALOG:
            raise ValueError("Invalid category.")

        if subcategory not in CATALOG[category]:
            raise ValueError(
                "Invalid category-subcategory mapping."
            )

        if row["Brand"] not in BRANDS[category]:
            raise ValueError("Invalid brand mapping.")

    if not (
        (df["Standard_Unit_Cost_USD"] > 0)
        & (df["List_Price_USD"] > 0)
        & (
            df["Standard_Unit_Cost_USD"]
            < df["List_Price_USD"]
        )
    ).all():
        raise ValueError(
            "Invalid product price-cost relationship."
        )

    launch_dates = pd.to_datetime(
        df["Launch_Date"]
    ).dt.date

    if not (
        (launch_dates >= date(2019, 1, 1))
        & (launch_dates <= SNAPSHOT_DATE)
    ).all():
        raise ValueError("Invalid launch dates.")

    valid_statuses = {"Active", "Discontinued"}

    if not set(df["Product_Status"]).issubset(
        valid_statuses
    ):
        raise ValueError("Invalid product status.")

    if df["Category"].nunique() != 4:
        raise ValueError("Expected four categories.")

    if df["Subcategory"].nunique() != 12:
        raise ValueError("Expected twelve subcategories.")


def main():
    products = generate_products()

    validate_products(products)

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    products.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
        float_format="%.2f",
    )

    print("\nNexaMart Products Table")
    print(products.head(10).to_string(index=False))

    print(f"\nTotal Products: {len(products)}")
    print("\nProducts by Category:")
    print(
        products["Category"]
        .value_counts()
        .to_string()
    )

    print(
        "\nActive Products:",
        (products["Product_Status"] == "Active").sum(),
    )

    print(
        "Discontinued Products:",
        (
            products["Product_Status"]
            == "Discontinued"
        ).sum(),
    )

    print("\nProducts Validation: PASSED")
    print(f"CSV Saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
