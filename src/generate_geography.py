
"""Generate and validate NexaMart's Geography reference table."""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "Data"

REGIONS_FILE = DATA_DIR / "regions.csv"
OUTPUT_FILE = DATA_DIR / "geography.csv"

EXPECTED_COLUMNS = [
    "Country_ID",
    "Country_Name",
    "Country_Code",
    "Region_ID",
]

COUNTRIES = [
    ("CTY-01", "United States", "USA", "REG-01"),
    ("CTY-02", "Canada", "CAN", "REG-01"),
    ("CTY-03", "United Kingdom", "GBR", "REG-02"),
    ("CTY-04", "Germany", "DEU", "REG-02"),
    ("CTY-05", "France", "FRA", "REG-02"),
    ("CTY-06", "India", "IND", "REG-03"),
    ("CTY-07", "Japan", "JPN", "REG-03"),
    ("CTY-08", "Australia", "AUS", "REG-03"),
    ("CTY-09", "Brazil", "BRA", "REG-04"),
    ("CTY-10", "Mexico", "MEX", "REG-04"),
]


def main():
    if not REGIONS_FILE.is_file():
        raise FileNotFoundError(
            "regions.csv not found. Run generate_regions.py first."
        )

    regions = pd.read_csv(REGIONS_FILE, dtype=str)

    required_region_columns = {"Region_ID", "Region_Name"}
    if not required_region_columns.issubset(regions.columns):
        raise ValueError("Invalid Regions table schema.")

    if regions["Region_ID"].isna().any():
        raise ValueError("Regions contains missing Region_ID values.")

    if not regions["Region_ID"].is_unique:
        raise ValueError("Duplicate Region_ID in Regions table.")

    geography = pd.DataFrame(
        COUNTRIES,
        columns=EXPECTED_COLUMNS,
    )

    if list(geography.columns) != EXPECTED_COLUMNS:
        raise ValueError("Geography column mismatch.")

    if len(geography) != 10:
        raise ValueError("Expected exactly 10 countries.")

    for column in EXPECTED_COLUMNS:
        if geography[column].isna().any():
            raise ValueError(f"Missing values in {column}.")

        if geography[column].str.strip().eq("").any():
            raise ValueError(f"Empty values in {column}.")

    for column in ["Country_ID", "Country_Name", "Country_Code"]:
        if not geography[column].is_unique:
            raise ValueError(f"Duplicate values in {column}.")

    if not geography["Country_Code"].str.fullmatch(r"[A-Z]{3}").all():
        raise ValueError("Invalid ISO Alpha-3 code format.")

    valid_region_ids = set(regions["Region_ID"])

    invalid_regions = (
        set(geography["Region_ID"]) - valid_region_ids
    )

    if invalid_regions:
        raise ValueError(
            f"Invalid Region_ID references: {invalid_regions}"
        )

    expected_region_counts = {
        "REG-01": 2,
        "REG-02": 3,
        "REG-03": 3,
        "REG-04": 2,
    }

    actual_region_counts = geography["Region_ID"].value_counts().to_dict()

    if actual_region_counts != expected_region_counts:
        raise ValueError("Country-to-region mapping mismatch.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    geography.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
    )

    print("\nNexaMart Geography Table")
    print(geography.to_string(index=False))

    print(f"\nTotal Countries: {len(geography)}")
    print(f"Regions Referenced: {geography['Region_ID'].nunique()}")
    print("Foreign Key Validation: PASSED")
    print("Geography Validation: PASSED")
    print(f"CSV Saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
