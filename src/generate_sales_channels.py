
"""Generate and validate NexaMart's Sales Channels reference table."""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "Data"
OUTPUT_FILE = DATA_DIR / "sales_channels.csv"

EXPECTED_COLUMNS = [
    "Channel_ID",
    "Channel_Name",
    "Channel_Type",
]

CHANNELS = [
    ("CH-01", "Company Website", "Digital"),
    ("CH-02", "Online Marketplace", "Digital"),
    ("CH-03", "Direct Sales Team", "Direct"),
    ("CH-04", "Distributor / Partner", "Partner"),
]


def main():
    channels = pd.DataFrame(
        CHANNELS,
        columns=EXPECTED_COLUMNS,
    )

    # Structural validation.
    if list(channels.columns) != EXPECTED_COLUMNS:
        raise ValueError("Sales Channels column mismatch.")

    if len(channels) != 4:
        raise ValueError("Expected exactly 4 sales channels.")

    for column in EXPECTED_COLUMNS:
        if channels[column].isna().any():
            raise ValueError(f"Missing values in {column}.")

        if channels[column].str.strip().eq("").any():
            raise ValueError(f"Empty values in {column}.")

    # Primary key and unique channel name.
    if not channels["Channel_ID"].is_unique:
        raise ValueError("Duplicate Channel_ID found.")

    if not channels["Channel_Name"].is_unique:
        raise ValueError("Duplicate Channel_Name found.")

    # Controlled channel types.
    valid_types = {"Digital", "Direct", "Partner"}

    if not set(channels["Channel_Type"]).issubset(valid_types):
        raise ValueError("Invalid Channel_Type found.")

    # Validate the exact approved reference mapping.
    if list(channels.itertuples(index=False, name=None)) != CHANNELS:
        raise ValueError("Sales channel reference mapping mismatch.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    channels.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
    )

    print("\nNexaMart Sales Channels Table")
    print(channels.to_string(index=False))

    print(f"\nTotal Channels: {len(channels)}")
    print("Primary Key Validation: PASSED")
    print("Channel Mapping Validation: PASSED")
    print("Sales Channels Validation: PASSED")
    print(f"CSV Saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
