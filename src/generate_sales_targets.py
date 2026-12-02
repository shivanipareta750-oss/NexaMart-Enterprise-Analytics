
"""Generate NexaMart independent monthly regional sales targets."""

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.generation_config import (
    RANDOM_SEED,
    START_DATE,
    END_DATE,
    REGION_COUNT,
    TARGET_GRAIN,
)

DATA = ROOT / "Data"
REGIONS_FILE = DATA / "regions.csv"
OUTPUT_FILE = DATA / "sales_targets.csv"

EXPECTED_COLUMNS = [
    "Target_ID",
    "Target_Month",
    "Region_ID",
    "Target_Revenue_USD",
]

CENT = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


def main():
    if not REGIONS_FILE.is_file():
        raise FileNotFoundError(
            "regions.csv missing. Generate Regions first."
        )

    regions = pd.read_csv(
        REGIONS_FILE,
        dtype=str,
    )

    if not {"Region_ID", "Region_Name"}.issubset(
        regions.columns
    ):
        raise ValueError("Invalid Regions schema.")

    if len(regions) != REGION_COUNT:
        raise ValueError("Unexpected number of regions.")

    if not regions["Region_ID"].is_unique:
        raise ValueError("Duplicate Region_ID.")

    if regions[["Region_ID", "Region_Name"]].isna().any().any():
        raise ValueError("Missing region values.")

    if TARGET_GRAIN != "Month-Region":
        raise ValueError("Unexpected target grain.")

    rng = np.random.default_rng(RANDOM_SEED + 606)

    months = pd.period_range(
        START_DATE,
        END_DATE,
        freq="M",
    )

    # Independent planning assumptions.
    # Not calculated from actual sales or Order_Items.
    #
    # Region scale varies because the synthetic company
    # expects different commercial opportunities.
    region_base_targets = {
        region_id: float(
            rng.lognormal(
                mean=np.log(2_800_000),
                sigma=0.45,
            )
        )
        for region_id in regions["Region_ID"]
    }

    # Regional growth expectations are different.
    annual_growth_assumptions = {
        region_id: float(
            rng.uniform(0.04, 0.19)
        )
        for region_id in regions["Region_ID"]
    }

    # Planning seasonality is not identical to
    # realized order-demand seasonality.
    planning_seasonality = {
        1: 0.92,
        2: 0.96,
        3: 1.04,
        4: 0.99,
        5: 1.01,
        6: 1.03,
        7: 0.97,
        8: 1.00,
        9: 1.06,
        10: 1.09,
        11: 1.15,
        12: 1.12,
    }

    records = []
    target_number = 1

    for region_id in regions["Region_ID"]:
        base_target = region_base_targets[region_id]
        annual_growth = annual_growth_assumptions[
            region_id
        ]

        # Persistent regional planning adjustments
        # create realistic target revisions.
        adjustment = 0.0

        for month_index, month in enumerate(months):
            adjustment = (
                0.65 * adjustment
                + float(rng.normal(0.0, 0.035))
            )

            trend = (
                1.0 + annual_growth
            ) ** (month_index / 12.0)

            season = planning_seasonality[
                month.month
            ]

            monthly_target = (
                base_target
                * trend
                * season
                * np.exp(adjustment)
            )

            target_amount = money(
                monthly_target
            )

            records.append({
                "Target_ID": (
                    f"TGT-{target_number:05d}"
                ),
                "Target_Month": (
                    month.start_time.date().isoformat()
                ),
                "Region_ID": region_id,
                "Target_Revenue_USD": (
                    f"{target_amount:.2f}"
                ),
            })

            target_number += 1

    targets = pd.DataFrame(
        records,
        columns=EXPECTED_COLUMNS,
    )

    expected_rows = len(months) * REGION_COUNT

    if len(targets) != expected_rows:
        raise ValueError(
            f"Expected {expected_rows} targets."
        )

    if expected_rows != 144:
        raise ValueError(
            "Expected 36 months x 4 regions = 144."
        )

    if not targets["Target_ID"].is_unique:
        raise ValueError("Duplicate Target_ID.")

    if targets[EXPECTED_COLUMNS].isna().any().any():
        raise ValueError("Missing target values.")

    if targets.duplicated(
        ["Target_Month", "Region_ID"]
    ).any():
        raise ValueError(
            "Duplicate Month-Region target."
        )

    if not targets["Region_ID"].isin(
        regions["Region_ID"]
    ).all():
        raise ValueError(
            "Invalid Region_ID foreign key."
        )

    target_months = pd.to_datetime(
        targets["Target_Month"]
    )

    if not target_months.dt.is_month_start.all():
        raise ValueError(
            "Target_Month must be first of month."
        )

    if not target_months.between(
        pd.Timestamp(START_DATE),
        pd.Timestamp(END_DATE),
    ).all():
        raise ValueError(
            "Target month outside reporting period."
        )

    if not (
        targets.groupby("Region_ID")[
            "Target_Month"
        ].nunique() == len(months)
    ).all():
        raise ValueError(
            "Incomplete monthly regional coverage."
        )

    amounts = targets[
        "Target_Revenue_USD"
    ].map(Decimal)

    if not (amounts > Decimal("0")).all():
        raise ValueError(
            "Non-positive revenue target."
        )

    DATA.mkdir(
        parents=True,
        exist_ok=True,
    )

    targets.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
    )

    print("\nNEXAMART SALES TARGETS TABLE")
    print("-" * 45)

    print(targets.head(10).to_string(index=False))

    print(f"\nTotal Target Records: {len(targets)}")
    print(f"Months Covered: {len(months)}")
    print(f"Regions Covered: {targets['Region_ID'].nunique()}")

    print("\nTargets by Year:")
    print(
        target_months.dt.year.value_counts().sort_index()
    )

    print("\nTarget Primary Key Validation: PASSED")
    print("Region Foreign Key Validation: PASSED")
    print("Month-Region Uniqueness Validation: PASSED")
    print("Monthly Coverage Validation: PASSED")
    print("Positive Target Validation: PASSED")
    print(f"CSV Saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
