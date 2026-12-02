
"""Generate and validate NexaMart synthetic customer master."""

from datetime import date, timedelta
from pathlib import Path
import sys

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.generation_config import (
    RANDOM_SEED,
    SNAPSHOT_DATE,
    TARGET_CUSTOMERS_APPROX,
)

DATA_DIR = PROJECT_ROOT / "Data"
GEOGRAPHY_FILE = DATA_DIR / "geography.csv"
OUTPUT_FILE = DATA_DIR / "customers.csv"

EXPECTED_COLUMNS = [
    "Customer_ID",
    "Customer_Name",
    "Customer_Type",
    "Customer_Segment",
    "Country_ID",
    "Acquisition_Date",
    "Customer_Status",
    "Industry",
]

INDUSTRIES = [
    "Technology",
    "Manufacturing",
    "Healthcare",
    "Retail",
    "Financial Services",
    "Education",
    "Professional Services",
    "Logistics",
    "Hospitality",
    "Construction",
]

FIRST_NAMES = [
    "Alex", "Jordan", "Taylor", "Morgan", "Avery",
    "Riley", "Casey", "Sam", "Jamie", "Robin",
    "Arjun", "Priya", "Mei", "Sofia", "Lucas",
    "Amara", "Noah", "Maya", "Daniel", "Aisha",
]

LAST_NAMES = [
    "Sharma", "Patel", "Brown", "Wilson", "Lee",
    "Martin", "Garcia", "Miller", "Kim", "Singh",
    "Silva", "Johnson", "Chen", "Kumar", "Taylor",
    "Anderson", "Clark", "Lopez", "Davis", "Tanaka",
]

COMPANY_PREFIXES = [
    "Aster", "Vertex", "Summit", "Orion", "Pioneer",
    "Meridian", "BluePeak", "Crestline", "NovaBridge",
    "Evergreen", "Horizon", "SilverOak", "Atlas",
    "BrightPath", "Northstar", "ClearPoint",
]

COMPANY_SUFFIXES = [
    "Solutions", "Industries", "Group", "Systems",
    "Enterprises", "Trading", "Services",
    "Technologies", "Holdings", "Partners",
]


def main():
    if not GEOGRAPHY_FILE.is_file():
        raise FileNotFoundError(
            "geography.csv missing. Generate Geography first."
        )

    geography = pd.read_csv(GEOGRAPHY_FILE, dtype=str)

    required = {"Country_ID", "Region_ID"}
    if not required.issubset(geography.columns):
        raise ValueError("Invalid Geography schema.")

    if (
        geography["Country_ID"].isna().any()
        or not geography["Country_ID"].is_unique
    ):
        raise ValueError("Invalid Geography primary keys.")

    rng = np.random.default_rng(RANDOM_SEED + 202)

    # Country-level customer population propensities.
    # These are simulation assumptions, not actual market shares.
    country_ids = geography["Country_ID"].to_numpy()

    country_weights = rng.dirichlet(
        np.full(len(country_ids), 2.5)
    )

    # Population scale is approximate, not a business KPI.
    customer_count = max(
        100,
        int(
            round(
                TARGET_CUSTOMERS_APPROX
                * rng.uniform(0.97, 1.03)
            )
        ),
    )

    # Customer type varies by country and customer profile.
    country_b2b_tendency = {
        country: float(rng.beta(3.0, 6.0))
        for country in country_ids
    }

    earliest_acquisition = date(2019, 1, 1)
    acquisition_days = (
        SNAPSHOT_DATE - earliest_acquisition
    ).days

    records = []

    for index in range(1, customer_count + 1):
        country = str(
            rng.choice(country_ids, p=country_weights)
        )

        customer_type = (
            "B2B"
            if rng.random() < country_b2b_tendency[country]
            else "B2C"
        )

        if customer_type == "B2B":
            segment = str(
                rng.choice(
                    ["SMB", "Mid-Market", "Enterprise"],
                    p=rng.dirichlet([5.0, 3.0, 1.5]),
                )
            )

            industry = str(rng.choice(INDUSTRIES))

            prefix = str(rng.choice(COMPANY_PREFIXES))
            suffix = str(rng.choice(COMPANY_SUFFIXES))

            customer_name = (
                f"{prefix} {suffix} {index:05d}"
            )

        else:
            segment = "Consumer"
            industry = None

            first_name = str(rng.choice(FIRST_NAMES))
            last_name = str(rng.choice(LAST_NAMES))

            customer_name = (
                f"{first_name} {last_name} {index:05d}"
            )

        # Non-uniform acquisition dates, with time-varying
        # acquisition intensity across the observation period.
        acquisition_position = float(
            rng.beta(1.8, 1.5)
        )

        acquisition_offset = min(
            acquisition_days,
            int(acquisition_position * acquisition_days),
        )

        acquisition_date = (
            earliest_acquisition
            + timedelta(days=acquisition_offset)
        )

        tenure_years = (
            SNAPSHOT_DATE - acquisition_date
        ).days / 365.25

        # CRM snapshot status, not derived from order activity.
        inactive_probability = (
            0.035
            + 0.20
            * tenure_years
            / (tenure_years + 3.0)
        )

        customer_status = (
            "Inactive"
            if rng.random() < inactive_probability
            else "Active"
        )

        records.append({
            "Customer_ID": f"CUS-{index:06d}",
            "Customer_Name": customer_name,
            "Customer_Type": customer_type,
            "Customer_Segment": segment,
            "Country_ID": country,
            "Acquisition_Date": acquisition_date.isoformat(),
            "Customer_Status": customer_status,
            "Industry": industry,
        })

    customers = pd.DataFrame(
        records,
        columns=EXPECTED_COLUMNS,
    )

    # Structural and relational validation.
    if list(customers.columns) != EXPECTED_COLUMNS:
        raise ValueError("Customer schema mismatch.")

    if not customers["Customer_ID"].is_unique:
        raise ValueError("Duplicate Customer_ID.")

    if not customers["Customer_Name"].is_unique:
        raise ValueError("Duplicate Customer_Name.")

    if customers["Customer_ID"].isna().any():
        raise ValueError("Missing Customer_ID.")

    if not customers["Customer_ID"].str.fullmatch(
        r"CUS-\d{6}"
    ).all():
        raise ValueError("Invalid Customer_ID format.")

    if not set(customers["Country_ID"]).issubset(
        set(geography["Country_ID"])
    ):
        raise ValueError("Invalid Country_ID foreign key.")

    if not set(customers["Customer_Type"]).issubset(
        {"B2B", "B2C"}
    ):
        raise ValueError("Invalid customer type.")

    valid_segments = {
        "SMB", "Mid-Market", "Enterprise", "Consumer"
    }

    if not set(customers["Customer_Segment"]).issubset(
        valid_segments
    ):
        raise ValueError("Invalid customer segment.")

    b2b = customers["Customer_Type"] == "B2B"
    b2c = customers["Customer_Type"] == "B2C"

    if not customers.loc[
        b2b, "Customer_Segment"
    ].isin(["SMB", "Mid-Market", "Enterprise"]).all():
        raise ValueError("Invalid B2B segment.")

    if not customers.loc[
        b2c, "Customer_Segment"
    ].eq("Consumer").all():
        raise ValueError("Invalid B2C segment.")

    if customers.loc[b2b, "Industry"].isna().any():
        raise ValueError("Missing B2B industry.")

    if customers.loc[b2c, "Industry"].notna().any():
        raise ValueError("B2C industry must be NULL.")

    if not customers.loc[b2b, "Industry"].isin(
        INDUSTRIES
    ).all():
        raise ValueError("Invalid B2B industry.")

    acquisition_dates = pd.to_datetime(
        customers["Acquisition_Date"]
    ).dt.date

    if not (
        (acquisition_dates >= earliest_acquisition)
        & (acquisition_dates <= SNAPSHOT_DATE)
    ).all():
        raise ValueError("Invalid acquisition dates.")

    if not customers["Customer_Status"].isin(
        ["Active", "Inactive"]
    ).all():
        raise ValueError("Invalid customer status.")

    required_non_null = [
        column for column in EXPECTED_COLUMNS
        if column != "Industry"
    ]

    if customers[required_non_null].isna().any().any():
        raise ValueError("Missing required customer values.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    customers.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
    )

    print("\nNexaMart Customers Table")
    print(customers.head(10).to_string(index=False))

    print(f"\nTotal Customers: {len(customers)}")

    print("\nCustomer Types:")
    print(customers["Customer_Type"].value_counts())

    print("\nCustomer Segments:")
    print(customers["Customer_Segment"].value_counts())

    print("\nCustomer Status:")
    print(customers["Customer_Status"].value_counts())

    print("\nCountries Represented:",
          customers["Country_ID"].nunique())

    print("Customer Primary Key Validation: PASSED")
    print("Geography Foreign Key Validation: PASSED")
    print("Customer Business Rules Validation: PASSED")
    print(f"CSV Saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
