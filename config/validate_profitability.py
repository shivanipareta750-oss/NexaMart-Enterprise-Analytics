
"""Investigate profitability patterns in NexaMart synthetic sales."""

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "Data"
CENT = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )


def main():
    items = pd.read_csv(
        DATA / "order_items.csv",
        dtype={
            "Unit_Price_USD": str,
            "Discount_Pct": str,
            "Unit_Cost_USD": str,
        },
    )
    orders = pd.read_csv(DATA / "orders.csv")
    products = pd.read_csv(DATA / "products.csv")

    sales = items.merge(
        orders[["Order_ID", "Order_Status"]],
        on="Order_ID",
        how="left",
        validate="many_to_one",
    )

    sales = sales.merge(
        products[["Product_ID", "Category", "Subcategory"]],
        on="Product_ID",
        how="left",
        validate="many_to_one",
    )

    if sales[["Order_Status", "Category"]].isna().any().any():
        raise ValueError("Missing order or product mapping.")

    sales = sales.loc[
        sales["Order_Status"] == "Completed"
    ].copy()

    if sales.empty:
        raise ValueError("No completed sales found.")

    # Decimal calculations match the financial validation.
    gross_values = []
    discount_values = []
    net_values = []
    cogs_values = []
    profit_values = []

    for row in sales.itertuples(index=False):
        quantity = Decimal(int(row.Quantity))
        price = money(row.Unit_Price_USD)
        cost = money(row.Unit_Cost_USD)
        discount_pct = Decimal(row.Discount_Pct)

        gross = money(quantity * price)
        discount = money(
            gross * discount_pct / Decimal("100")
        )
        net = money(gross - discount)
        cogs = money(quantity * cost)
        profit = money(net - cogs)

        gross_values.append(float(gross))
        discount_values.append(float(discount))
        net_values.append(float(net))
        cogs_values.append(float(cogs))
        profit_values.append(float(profit))

    sales["Gross"] = gross_values
    sales["Discount"] = discount_values
    sales["Net"] = net_values
    sales["COGS"] = cogs_values
    sales["Profit"] = profit_values

    sales["Loss_Making"] = sales["Profit"] < 0

    total_lines = len(sales)
    loss_lines = int(sales["Loss_Making"].sum())

    loss_rate = loss_lines / total_lines * 100

    gross = sales["Gross"].sum()
    discount = sales["Discount"].sum()
    net = sales["Net"].sum()
    cogs = sales["COGS"].sum()
    profit = sales["Profit"].sum()

    print("\nNEXAMART PROFITABILITY INVESTIGATION")
    print("=" * 55)

    print(f"Completed Item Lines: {total_lines:,}")
    print(f"Negative Profit Lines: {loss_lines:,}")
    print(f"Loss-Making Line Rate: {loss_rate:.2f}%")

    print(f"\nNet Revenue: ${net:,.2f}")
    print(f"Gross Profit: ${profit:,.2f}")
    print(f"Gross Margin: {profit / net * 100:.2f}%")
    print(f"Discount / Gross Revenue: {discount / gross * 100:.2f}%")

    print("\nCATEGORY-WISE PROFITABILITY")
    category_summary = sales.groupby("Category").agg(
        Lines=("Order_Item_ID", "count"),
        Loss_Lines=("Loss_Making", "sum"),
        Net_Revenue=("Net", "sum"),
        Gross_Profit=("Profit", "sum"),
    )

    category_summary["Loss_Rate_Pct"] = (
        category_summary["Loss_Lines"]
        / category_summary["Lines"] * 100
    ).round(2)

    category_summary["Margin_Pct"] = (
        category_summary["Gross_Profit"]
        / category_summary["Net_Revenue"] * 100
    ).round(2)

    print(category_summary.to_string())

    print("\nDISCOUNT IMPACT")
    sales["Discount_Band"] = pd.cut(
        sales["Discount_Pct"].astype(float),
        bins=[-0.01, 5, 10, 15, 20, 35],
        labels=["0-5%", "5-10%", "10-15%", "15-20%", "20-35%"],
        include_lowest=True,
    )

    discount_summary = sales.groupby(
        "Discount_Band",
        observed=True,
    ).agg(
        Lines=("Order_Item_ID", "count"),
        Loss_Lines=("Loss_Making", "sum"),
        Net_Revenue=("Net", "sum"),
        Gross_Profit=("Profit", "sum"),
    )

    discount_summary["Loss_Rate_Pct"] = (
        discount_summary["Loss_Lines"]
        / discount_summary["Lines"] * 100
    ).round(2)

    discount_summary["Margin_Pct"] = (
        discount_summary["Gross_Profit"]
        / discount_summary["Net_Revenue"] * 100
    ).round(2)

    print(discount_summary.to_string())

    print("\nNEGATIVE-PROFIT SEVERITY")
    losses = sales.loc[sales["Loss_Making"]].copy()

    if not losses.empty:
        losses["Loss_As_Pct_Of_Net"] = (
            -losses["Profit"] / losses["Net"] * 100
        )

        print(
            "Median Loss Severity:",
            f"{losses['Loss_As_Pct_Of_Net'].median():.2f}%",
        )
        print(
            "90th Percentile Loss Severity:",
            f"{losses['Loss_As_Pct_Of_Net'].quantile(0.90):.2f}%",
        )

        print("\nFIVE LARGEST LOSS-MAKING LINES")
        print(
            losses.nsmallest(5, "Profit")[
                [
                    "Order_Item_ID",
                    "Category",
                    "Quantity",
                    "Unit_Price_USD",
                    "Discount_Pct",
                    "Unit_Cost_USD",
                    "Net",
                    "Profit",
                ]
            ].to_string(index=False)
        )

    print("\nPROFITABILITY INVESTIGATION: COMPLETED")
    print("Note: Results are diagnostic, not a PASS/FAIL judgment.")


if __name__ == "__main__":
    main()
