
"""Generate synthetic NexaMart returns with financial and date controls."""

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.generation_config import (
    RANDOM_SEED,
    SNAPSHOT_DATE,
    RETURN_REQUEST_WINDOW_DAYS,
    REFUND_PROCESSING_SLA_DAYS,
)

DATA = ROOT / "Data"
CENT = Decimal("0.01")

COLUMNS = [
    "Return_ID",
    "Order_Item_ID",
    "Return_Request_Date",
    "Return_Completion_Date",
    "Return_Quantity",
    "Return_Reason",
    "Return_Status",
    "Refund_Amount_USD",
]

REASONS = [
    "Damaged Product",
    "Defective Product",
    "Incorrect Item",
    "Not as Described",
    "Changed Requirements",
    "Delivery Issue",
]


def money(value):
    return Decimal(str(value)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )


def main():
    items_path = DATA / "order_items.csv"
    orders_path = DATA / "orders.csv"
    products_path = DATA / "products.csv"

    for path in [items_path, orders_path, products_path]:
        if not path.exists():
            raise FileNotFoundError(
                f"Required source missing: {path.name}"
            )

    items = pd.read_csv(
        items_path,
        dtype={
            "Unit_Price_USD": str,
            "Discount_Pct": str,
            "Unit_Cost_USD": str,
        },
    )

    orders = pd.read_csv(
        orders_path,
        parse_dates=["Order_Date"],
    )

    products = pd.read_csv(products_path)

    if not items["Order_Item_ID"].is_unique:
        raise ValueError("Duplicate Order_Item_ID.")

    if not orders["Order_ID"].is_unique:
        raise ValueError("Duplicate Order_ID.")

    if not products["Product_ID"].is_unique:
        raise ValueError("Duplicate Product_ID.")

    sales = items.merge(
        orders[["Order_ID", "Order_Date", "Order_Status"]],
        on="Order_ID",
        how="left",
        validate="many_to_one",
    )

    sales = sales.merge(
        products[["Product_ID", "Category"]],
        on="Product_ID",
        how="left",
        validate="many_to_one",
    )

    if sales[["Order_Date", "Order_Status", "Category"]].isna().any().any():
        raise ValueError("Missing order or product mapping.")

    completed = sales.loc[
        sales["Order_Status"] == "Completed"
    ].copy()

    rng = np.random.default_rng(RANDOM_SEED + 505)
    snapshot = pd.Timestamp(SNAPSHOT_DATE)

    # Category-specific return propensities.
    # Simulation assumptions, not actual market benchmarks.
    category_return_probability = {
        "Electronics": 0.055,
        "Office Supplies": 0.020,
        "Furniture": 0.045,
        "Business Equipment": 0.040,
    }

    records = []
    return_number = 1

    for row in completed.itertuples(index=False):
        order_date = row.Order_Date

        # At least one calendar day must remain for a
        # post-purchase return request.
        days_available = min(
            RETURN_REQUEST_WINDOW_DAYS,
            (snapshot - order_date).days,
        )

        if days_available < 1:
            continue

        base_probability = (
            category_return_probability[row.Category]
        )

        # Higher quantities create somewhat more exposure
        # to return events, without forcing fixed rates.
        quantity_factor = (
            1.0 + 0.08 * np.log1p(int(row.Quantity))
        )

        probability = min(
            0.25,
            base_probability * quantity_factor,
        )

        if rng.random() >= probability:
            continue

        quantity = int(row.Quantity)

        # Partial returns are possible.
        if quantity == 1:
            return_quantity = 1
        else:
            fraction = float(rng.beta(1.5, 3.0))
            return_quantity = max(
                1,
                min(
                    quantity,
                    int(np.ceil(quantity * fraction)),
                ),
            )

        # Requests are within 30 days and cannot
        # occur after the reporting snapshot.
        request_delay = int(
            rng.integers(1, days_available + 1)
        )

        request_date = (
            order_date + pd.Timedelta(days=request_delay)
        )

        reason = str(rng.choice(REASONS))

        age_days = (snapshot - request_date).days

        # Status is observed as of the snapshot date.
        # Recent requests may still be unresolved.
        if age_days <= 4:
            statuses = ["Requested", "Approved", "Rejected"]
            probabilities = [0.72, 0.23, 0.05]
        elif age_days <= 14:
            statuses = [
                "Requested", "Approved",
                "Rejected", "Completed",
            ]
            probabilities = [0.18, 0.40, 0.12, 0.30]
        else:
            statuses = [
                "Requested", "Approved",
                "Rejected", "Completed",
            ]
            probabilities = [0.03, 0.07, 0.12, 0.78]

        status = str(
            rng.choice(statuses, p=probabilities)
        )

        completion_date = None
        refund_amount = Decimal("0.00")

        if status == "Completed":
            # Processing duration varies; some cases
            # breach the 14-day operational SLA.
            if rng.random() < 0.86:
                processing_days = int(
                    rng.integers(
                        1,
                        REFUND_PROCESSING_SLA_DAYS + 1,
                    )
                )
            else:
                processing_days = int(
                    rng.integers(
                        REFUND_PROCESSING_SLA_DAYS + 1,
                        REFUND_PROCESSING_SLA_DAYS + 20,
                    )
                )

            completion = (
                request_date
                + pd.Timedelta(days=processing_days)
            )

            # A case cannot be completed in the future.
            # Keep it open as Approved if processing
            # would extend beyond the snapshot.
            if completion > snapshot:
                status = "Approved"
            else:
                completion_date = completion.date().isoformat()

                unit_price = money(row.Unit_Price_USD)
                discount_pct = Decimal(row.Discount_Pct)

                # Original discounted line revenue.
                original_gross = money(
                    Decimal(quantity) * unit_price
                )

                original_discount = money(
                    original_gross
                    * discount_pct
                    / Decimal("100")
                )

                original_net = money(
                    original_gross - original_discount
                )

                # Partial refund based on the same
                # discounted price, with rounding.
                if return_quantity == quantity:
                    refund_amount = original_net
                else:
                    refund_amount = money(
                        original_net
                        * Decimal(return_quantity)
                        / Decimal(quantity)
                    )

                if refund_amount > original_net:
                    raise ValueError(
                        "Refund exceeds original line net."
                    )

        records.append({
            "Return_ID": f"RET-{return_number:07d}",
            "Order_Item_ID": row.Order_Item_ID,
            "Return_Request_Date": request_date.date().isoformat(),
            "Return_Completion_Date": completion_date,
            "Return_Quantity": return_quantity,
            "Return_Reason": reason,
            "Return_Status": status,
            "Refund_Amount_USD": f"{refund_amount:.2f}",
        })

        return_number += 1

    returns = pd.DataFrame(
        records,
        columns=COLUMNS,
    )

    if returns.empty:
        raise ValueError("No returns generated.")

    if not returns["Return_ID"].is_unique:
        raise ValueError("Duplicate Return_ID.")

    if not returns["Order_Item_ID"].is_unique:
        raise ValueError(
            "Multiple returns for same item not supported."
        )

    if not returns["Order_Item_ID"].isin(
        completed["Order_Item_ID"]
    ).all():
        raise ValueError("Return linked to non-completed order.")

    if not returns["Return_Status"].isin(
        ["Requested", "Approved", "Rejected", "Completed"]
    ).all():
        raise ValueError("Invalid return status.")

    completed_mask = (
        returns["Return_Status"] == "Completed"
    )

    if returns.loc[
        completed_mask, "Return_Completion_Date"
    ].isna().any():
        raise ValueError("Completed return missing completion date.")

    if returns.loc[
        ~completed_mask, "Return_Completion_Date"
    ].notna().any():
        raise ValueError("Open/rejected return has completion date.")

    refund_values = returns["Refund_Amount_USD"].map(
        Decimal
    )

    if (refund_values < 0).any():
        raise ValueError("Negative refund.")

    if (
        refund_values.loc[~completed_mask]
        != Decimal("0.00")
    ).any():
        raise ValueError("Refund issued for non-completed return.")

    if (
        refund_values.loc[completed_mask]
        <= Decimal("0.00")
    ).any():
        raise ValueError("Completed return missing refund.")

    request_dates = pd.to_datetime(
        returns["Return_Request_Date"]
    )

    completion_dates = pd.to_datetime(
        returns["Return_Completion_Date"]
    )

    if (request_dates > snapshot).any():
        raise ValueError("Request after snapshot.")

    if (completion_dates.dropna() > snapshot).any():
        raise ValueError("Completion after snapshot.")

    if (
        completion_dates.loc[completed_mask]
        < request_dates.loc[completed_mask]
    ).any():
        raise ValueError("Completion before request.")

    source = completed.set_index("Order_Item_ID")

    original_dates = returns["Order_Item_ID"].map(
        source["Order_Date"]
    )

    request_delays = (
        request_dates - original_dates
    ).dt.days

    if not request_delays.between(
        1, RETURN_REQUEST_WINDOW_DAYS
    ).all():
        raise ValueError("Return outside request window.")

    original_quantities = returns["Order_Item_ID"].map(
        source["Quantity"]
    )

    if not (
        (returns["Return_Quantity"] > 0)
        & (
            returns["Return_Quantity"]
            <= original_quantities
        )
    ).all():
        raise ValueError("Invalid return quantity.")

    # Independent refund ceiling check.
    for row in returns.itertuples(index=False):
        original = source.loc[row.Order_Item_ID]

        gross = money(
            Decimal(int(original.Quantity))
            * money(original.Unit_Price_USD)
        )

        discount = money(
            gross
            * Decimal(original.Discount_Pct)
            / Decimal("100")
        )

        net = money(gross - discount)

        if Decimal(row.Refund_Amount_USD) > net:
            raise ValueError(
                f"Refund exceeds net sale: {row.Return_ID}"
            )

    DATA.mkdir(parents=True, exist_ok=True)

    returns.to_csv(
        DATA / "returns.csv",
        index=False,
        encoding="utf-8",
    )

    print("\nNEXAMART RETURNS TABLE")
    print("-" * 45)

    print(f"Total Returns: {len(returns):,}")

    print("\nReturn Status:")
    print(returns["Return_Status"].value_counts())

    total_refunds = sum(
        refund_values,
        Decimal("0.00"),
    )

    print(f"\nCompleted Refund Amount: ${total_refunds:,.2f}")

    print("Returns Primary Key Validation: PASSED")
    print("Order Items Foreign Key Validation: PASSED")
    print("Return Quantity Validation: PASSED")
    print("Return Date Validation: PASSED")
    print("Refund Integrity Validation: PASSED")
    print("Snapshot Cutoff Validation: PASSED")
    print(f"CSV Saved: {DATA / 'returns.csv'}")


if __name__ == "__main__":
    main()
