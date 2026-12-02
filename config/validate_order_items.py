
"""Validate NexaMart order-item data and financial calculations."""

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "Data"

ITEMS_FILE = DATA_DIR / "order_items.csv"
ORDERS_FILE = DATA_DIR / "orders.csv"
PRODUCTS_FILE = DATA_DIR / "products.csv"

CENT = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )


def main():
    for file_path in [ITEMS_FILE, ORDERS_FILE, PRODUCTS_FILE]:
        if not file_path.is_file():
            raise FileNotFoundError(f"Missing file: {file_path.name}")

    items = pd.read_csv(
        ITEMS_FILE,
        dtype={
            "Unit_Price_USD": str,
            "Discount_Pct": str,
            "Unit_Cost_USD": str,
        },
    )
    orders = pd.read_csv(ORDERS_FILE)
    products = pd.read_csv(PRODUCTS_FILE)

    # 1. Structural checks
    assert items["Order_Item_ID"].is_unique, "Duplicate item IDs"
    assert orders["Order_ID"].is_unique, "Duplicate order IDs"
    assert products["Product_ID"].is_unique, "Duplicate product IDs"

    assert not items.isna().any().any(), "Missing order-item values"
    assert not orders.isna().any().any(), "Missing order values"

    assert items["Order_ID"].isin(orders["Order_ID"]).all(), (
        "Invalid order foreign key"
    )
    assert items["Product_ID"].isin(products["Product_ID"]).all(), (
        "Invalid product foreign key"
    )

    assert not items.duplicated(
        ["Order_ID", "Product_ID"]
    ).any(), "Duplicate product within an order"

    assert (items["Quantity"] > 0).all(), "Invalid quantities"
    assert items["Order_ID"].nunique() == len(orders), (
        "Some orders have no items"
    )

    # 2. Revenue recognition
    order_status = orders.set_index("Order_ID")["Order_Status"]

    items["Order_Status"] = items["Order_ID"].map(order_status)

    assert items["Order_Status"].notna().all(), (
        "Missing order status"
    )

    assert items["Order_Status"].isin(
        ["Completed", "Cancelled", "Pending"]
    ).all(), "Unexpected order status"

    # 3. Financial calculations with Decimal arithmetic
    gross_total = Decimal("0.00")
    discount_total = Decimal("0.00")
    net_total = Decimal("0.00")
    cogs_total = Decimal("0.00")
    profit_total = Decimal("0.00")

    invalid_financial_rows = 0
    negative_profit_lines = 0
    completed_line_count = 0

    for row in items.itertuples(index=False):
        quantity = int(row.Quantity)
        unit_price = money(row.Unit_Price_USD)
        unit_cost = money(row.Unit_Cost_USD)
        discount_pct = Decimal(str(row.Discount_Pct))

        if (
            quantity <= 0
            or unit_price <= 0
            or unit_cost <= 0
            or not Decimal("0") <= discount_pct <= Decimal("35")
        ):
            invalid_financial_rows += 1
            continue

        gross = money(Decimal(quantity) * unit_price)
        discount = money(
            gross * discount_pct / Decimal("100")
        )
        net = money(gross - discount)
        cogs = money(Decimal(quantity) * unit_cost)
        profit = money(net - cogs)

        if net < 0 or discount > gross:
            invalid_financial_rows += 1

        # Cancelled and Pending orders are excluded.
        if row.Order_Status != "Completed":
            continue

        completed_line_count += 1
        gross_total += gross
        discount_total += discount
        net_total += net
        cogs_total += cogs
        profit_total += profit

        if profit < 0:
            negative_profit_lines += 1

    assert invalid_financial_rows == 0, (
        f"Invalid financial rows: {invalid_financial_rows}"
    )

    assert gross_total - discount_total == net_total, (
        "Gross - Discount != Net Revenue"
    )

    assert net_total - cogs_total == profit_total, (
        "Net Revenue - COGS != Gross Profit"
    )

    assert gross_total >= net_total >= 0, (
        "Invalid revenue totals"
    )

    assert cogs_total > 0, "Invalid COGS total"

    gross_margin = (
        profit_total / net_total * Decimal("100")
        if net_total > 0
        else Decimal("0")
    )

    # 4. Product launch integrity
    order_dates = pd.to_datetime(
        items["Order_ID"].map(
            orders.set_index("Order_ID")["Order_Date"]
        )
    )
    launch_dates = pd.to_datetime(
        items["Product_ID"].map(
            products.set_index("Product_ID")["Launch_Date"]
        )
    )

    assert (order_dates >= launch_dates).all(), (
        "Product sold before launch"
    )

    # 5. Final report
    print("\nNEXAMART FINANCIAL INTEGRITY REPORT")
    print("-" * 48)

    print(f"Total Orders: {len(orders):,}")
    print(f"Total Order Items: {len(items):,}")
    print(f"Completed Order Items: {completed_line_count:,}")
    print(f"Average Lines per Order: {len(items)/len(orders):.2f}")

    print("\nRECOGNIZED FINANCIAL KPIs (COMPLETED ORDERS)")
    print(f"Gross Revenue: ${gross_total:,.2f}")
    print(f"Discount Amount: ${discount_total:,.2f}")
    print(f"Net Revenue: ${net_total:,.2f}")
    print(f"COGS: ${cogs_total:,.2f}")
    print(f"Gross Profit: ${profit_total:,.2f}")
    print(f"Gross Margin: {gross_margin:.2f}%")

    print("\nDATA QUALITY")
    print(f"Invalid Financial Rows: {invalid_financial_rows}")
    print(f"Negative Profit Lines: {negative_profit_lines:,}")
    print("Primary Key Validation: PASSED")
    print("Foreign Key Validation: PASSED")
    print("Product Launch Validation: PASSED")
    print("Revenue Recognition Validation: PASSED")
    print("Financial Reconciliation: PASSED")

    print("\nNote: Refunds are not yet deducted.")
    print("FINANCIAL INTEGRITY VALIDATION: PASSED")


if __name__ == "__main__":
    main()
