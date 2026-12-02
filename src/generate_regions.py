
"""Generate and validate NexaMart's Regions reference table."""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "Data"
OUTPUT_FILE = OUTPUT_DIR / "regions.csv"

REGIONS = [
    {"Region_ID": "REG-01", "Region_Name": "North America"},
    {"Region_ID": "REG-02", "Region_Name": "Europe"},
    {"Region_ID": "REG-03", "Region_Name": "Asia Pacific"},
    {"Region_ID": "REG-04", "Region_Name": "Latin America"},
]


def main():
    df = pd.DataFrame(REGIONS)

    # Validate schema and reference-data integrity.
    assert list(df.columns) == ["Region_ID", "Region_Name"]
    assert len(df) == 4, "Expected exactly four regions."
    assert df["Region_ID"].is_unique, "Duplicate Region_ID found."
    assert df["Region_Name"].is_unique, "Duplicate Region_Name found."
    assert not df.isna().any().any(), "Missing values found."
    assert not df.astype(str).eq("").any().any(), "Empty values found."

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8")

    print("NexaMart Regions Table")
    print(df.to_string(index=False))
    print(f"\nTotal Regions: {len(df)}")
    print(f"CSV Saved: {OUTPUT_FILE}")
    print("Validation: PASSED")


if __name__ == "__main__":
    main()
