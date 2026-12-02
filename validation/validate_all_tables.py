
"""Independent end-to-end audit of NexaMart's nine source tables."""

from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.generation_config import (
    START_DATE,
    END_DATE,
    SNAPSHOT_DATE,
    MIN_EXPECTED_ORDER_ITEMS,
    RETURN_REQUEST_WINDOW_DAYS,
    REFUND_PROCESSING_SLA_DAYS,
)

DATA = ROOT / "Data"
CENT = Decimal("0.01")
ZERO = Decimal("0.00")

SCHEMAS = {
    "regions": ["Region_ID", "Region_Name"],
    "geography": [
        "Country_ID", "Country_Name", "Country_Code", "Region_ID"
    ],
    "sales_channels": [
        "Channel_ID", "Channel_Name", "Channel_Type"
    ],
    "products": [
        "Product_ID", "Product_Name", "Category",
        "Subcategory", "Brand", "Standard_Unit_Cost_USD",
        "List_Price_USD", "Launch_Date", "Product_Status"
    ],
    "customers": [
        "Customer_ID", "Customer_Name", "Customer_Type",
        "Customer_Segment", "Country_ID", "Acquisition_Date",
        "Customer_Status", "Industry"
    ],
    "orders": [
        "Order_ID", "Customer_ID", "Order_Date",
        "Channel_ID", "Order_Status", "Shipping_Country_ID"
    ],
    "order_items": [
        "Order_Item_ID", "Order_ID", "Product_ID", "Quantity",
        "Unit_Price_USD", "Discount_Pct", "Unit_Cost_USD"
    ],
    "returns": [
        "Return_ID", "Order_Item_ID", "Return_Request_Date",
        "Return_Completion_Date", "Return_Quantity",
        "Return_Reason", "Return_Status", "Refund_Amount_USD"
    ],
    "sales_targets": [
        "Target_ID", "Target_Month", "Region_ID",
        "Target_Revenue_USD"
    ],
}

PRIMARY_KEYS = {
    "regions": "Region_ID",
    "geography": "Country_ID",
    "sales_channels": "Channel_ID",
    "products": "Product_ID",
    "customers": "Customer_ID",
    "orders": "Order_ID",
    "order_items": "Order_Item_ID",
    "returns": "Return_ID",
    "sales_targets": "Target_ID",
}

FOREIGN_KEYS = [
    ("geography", "Region_ID", "regions", "Region_ID"),
    ("customers", "Country_ID", "geography", "Country_ID"),
    ("orders", "Customer_ID", "customers", "Customer_ID"),
    ("orders", "Channel_ID", "sales_channels", "Channel_ID"),
    ("orders", "Shipping_Country_ID", "geography", "Country_ID"),
    ("order_items", "Order_ID", "orders", "Order_ID"),
    ("order_items", "Product_ID", "products", "Product_ID"),
    ("returns", "Order_Item_ID", "order_items", "Order_Item_ID"),
    ("sales_targets", "Region_ID", "regions", "Region_ID"),
]

DECIMAL_COLUMNS = {
    "products": ["Standard_Unit_Cost_USD", "List_Price_USD"],
    "order_items": [
        "Unit_Price_USD", "Discount_Pct", "Unit_Cost_USD"
    ],
    "returns": ["Refund_Amount_USD"],
    "sales_targets": ["Target_Revenue_USD"],
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def decimal_value(value, label):
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"Invalid decimal in {label}") from exc

    check(result.is_finite(), f"Non-finite decimal: {label}")
    check(
        result == result.quantize(CENT),
        f"More than two decimal places: {label}"
    )
    return result


def money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def load_tables():
    tables = {}

    for name, columns in SCHEMAS.items():
        path = DATA / f"{name}.csv"
        check(path.is_file(), f"Missing source file: {path.name}")

        dtype = {
            column: str
            for column in DECIMAL_COLUMNS.get(name, [])
        }

        frame = pd.read_csv(path, dtype=dtype)

        check(
            list(frame.columns) == columns,
            f"{name}: schema mismatch"
        )
        check(not frame.empty, f"{name}: empty table")

        pk = PRIMARY_KEYS[name]
        check(
            frame[pk].notna().all() and frame[pk].is_unique,
            f"{name}: invalid primary key"
        )
        check(
            not frame.duplicated().any(),
            f"{name}: duplicate full rows"
        )

        required = [
            column for column in columns
            if not (name == "customers" and column == "Industry")
            and not (
                name == "returns"
                and column == "Return_Completion_Date"
            )
        ]
        check(
            not frame[required].isna().any().any(),
            f"{name}: missing required values"
        )

        tables[name] = frame
        print(f"  {name:16s} {len(frame):>10,} rows")

    print("Schema and Primary Key Checks: PASSED")
    return tables


def validate_relationships(tables):
    for child, fk, parent, pk in FOREIGN_KEYS:
        check(
            tables[child][fk].isin(tables[parent][pk]).all(),
            f"Invalid FK: {child}.{fk} -> {parent}.{pk}"
        )

    check(len(FOREIGN_KEYS) == 9, "Unexpected FK count")
    print("All 9 Foreign Key Relationships: PASSED")


def validate_dimensions(t):
    check(len(t["regions"]) == 4, "Expected 4 regions")
    check(len(t["geography"]) == 10, "Expected 10 countries")
    check(len(t["sales_channels"]) == 4, "Expected 4 channels")
    check(len(t["products"]) == 600, "Expected 600 products")

    check(
        t["geography"]["Country_Code"].str.fullmatch(
            r"[A-Z]{3}"
        ).all(),
        "Invalid country codes"
    )
    check(
        t["geography"]["Country_Code"].is_unique,
        "Duplicate country codes"
    )

    p = t["products"]
    check(
        p["Category"].isin([
            "Electronics", "Office Supplies",
            "Furniture", "Business Equipment"
        ]).all(),
        "Invalid product category"
    )
    check(
        p["Product_Status"].isin([
            "Active", "Discontinued"
        ]).all(),
        "Invalid product status"
    )

    launch = pd.to_datetime(p["Launch_Date"])
    check(
        launch.le(pd.Timestamp(SNAPSHOT_DATE)).all(),
        "Product launched after snapshot"
    )

    for row in p.itertuples(index=False):
        cost = decimal_value(
            row.Standard_Unit_Cost_USD, "product cost"
        )
        price = decimal_value(
            row.List_Price_USD, "product price"
        )
        check(
            ZERO < cost < price,
            f"Invalid product economics: {row.Product_ID}"
        )

    c = t["customers"]
    b2b = c["Customer_Type"].eq("B2B")
    b2c = c["Customer_Type"].eq("B2C")

    check(
        (b2b | b2c).all(),
        "Invalid customer type"
    )
    check(
        c.loc[b2b, "Customer_Segment"].isin([
            "SMB", "Mid-Market", "Enterprise"
        ]).all(),
        "Invalid B2B segment"
    )
    check(
        c.loc[b2c, "Customer_Segment"].eq(
            "Consumer"
        ).all(),
        "Invalid B2C segment"
    )
    check(
        c.loc[b2b, "Industry"].notna().all(),
        "Missing B2B industry"
    )
    check(
        c.loc[b2c, "Industry"].isna().all(),
        "B2C industry should be NULL"
    )
    check(
        c["Customer_Status"].isin([
            "Active", "Inactive"
        ]).all(),
        "Invalid customer status"
    )

    acquired = pd.to_datetime(c["Acquisition_Date"])
    check(
        acquired.le(pd.Timestamp(SNAPSHOT_DATE)).all(),
        "Customer acquired after snapshot"
    )

    print("Dimension Business Rules: PASSED")


def validate_orders_and_items(t):
    o = t["orders"]
    i = t["order_items"]
    c = t["customers"]
    p = t["products"]

    dates = pd.to_datetime(o["Order_Date"])
    check(
        dates.between(
            pd.Timestamp(START_DATE),
            pd.Timestamp(END_DATE)
        ).all(),
        "Order outside reporting period"
    )
    check(
        o["Order_Status"].isin([
            "Completed", "Cancelled", "Pending"
        ]).all(),
        "Invalid order status"
    )

    acquired = pd.to_datetime(
        o["Customer_ID"].map(
            c.set_index("Customer_ID")["Acquisition_Date"]
        )
    )
    check(
        dates.ge(acquired).all(),
        "Order before customer acquisition"
    )

    check(
        i["Order_ID"].nunique() == len(o),
        "Some orders have no items"
    )
    check(
        len(i) >= MIN_EXPECTED_ORDER_ITEMS,
        "Insufficient order-item scale"
    )
    check(
        not i.duplicated([
            "Order_ID", "Product_ID"
        ]).any(),
        "Duplicate product within order"
    )
    check(
        pd.to_numeric(i["Quantity"], errors="coerce")
        .gt(0).all(),
        "Invalid item quantities"
    )

    item_order_dates = pd.to_datetime(
        i["Order_ID"].map(
            o.set_index("Order_ID")["Order_Date"]
        )
    )
    item_launch_dates = pd.to_datetime(
        i["Product_ID"].map(
            p.set_index("Product_ID")["Launch_Date"]
        )
    )
    check(
        item_order_dates.ge(item_launch_dates).all(),
        "Product sold before launch"
    )

    print("Order Dates and Product Availability: PASSED")
    print("Order Coverage and Quantity Rules: PASSED")


def validate_financials(t):
    items = t["order_items"]
    orders = t["orders"]

    statuses = orders.set_index("Order_ID")["Order_Status"]
    gross_total = ZERO
    discount_total = ZERO
    net_total = ZERO
    cogs_total = ZERO
    profit_total = ZERO
    loss_lines = 0
    completed_lines = 0

    item_net = {}
    item_quantity = {}
    item_completed = {}

    for row in items.itertuples(index=False):
        qty = int(row.Quantity)
        price = decimal_value(
            row.Unit_Price_USD, "item price"
        )
        cost = decimal_value(
            row.Unit_Cost_USD, "item cost"
        )
        pct = decimal_value(
            row.Discount_Pct, "discount percentage"
        )

        check(qty > 0, "Invalid quantity")
        check(price > ZERO and cost > ZERO, "Invalid unit values")
        check(
            Decimal("0") <= pct <= Decimal("35"),
            "Invalid discount"
        )

        gross = money(Decimal(qty) * price)
        discount = money(
            gross * pct / Decimal("100")
        )
        net = money(gross - discount)
        cogs = money(Decimal(qty) * cost)
        profit = money(net - cogs)

        check(
            gross - discount == net,
            "Line revenue reconciliation failed"
        )
        check(
            net - cogs == profit,
            "Line profit reconciliation failed"
        )

        status = statuses.loc[row.Order_ID]
        item_net[row.Order_Item_ID] = net
        item_quantity[row.Order_Item_ID] = qty
        item_completed[row.Order_Item_ID] = (
            status == "Completed"
        )

        if status != "Completed":
            continue

        completed_lines += 1
        gross_total += gross
        discount_total += discount
        net_total += net
        cogs_total += cogs
        profit_total += profit

        if profit < ZERO:
            loss_lines += 1

    check(
        gross_total - discount_total == net_total,
        "Total revenue reconciliation failed"
    )
    check(
        net_total - cogs_total == profit_total,
        "Total profit reconciliation failed"
    )

    print("Financial Reconciliation: PASSED")
    print(f"  Completed Item Lines: {completed_lines:,}")
    print(f"  Gross Revenue: ${gross_total:,.2f}")
    print(f"  Discount Amount: ${discount_total:,.2f}")
    print(f"  Net Revenue: ${net_total:,.2f}")
    print(f"  COGS: ${cogs_total:,.2f}")
    print(f"  Gross Profit: ${profit_total:,.2f}")
    print(f"  Negative-Profit Lines: {loss_lines:,}")

    return item_net, item_quantity, item_completed, net_total


def validate_returns(t, item_net, item_quantity, item_completed, net_total):
    r = t["returns"]
    items = t["order_items"]
    orders = t["orders"]

    item_order = items.set_index("Order_Item_ID")["Order_ID"]
    order_date = orders.set_index("Order_ID")["Order_Date"]

    allowed_statuses = {
        "Requested", "Approved", "Rejected", "Completed"
    }
    allowed_reasons = {
        "Damaged Product", "Defective Product", "Incorrect Item",
        "Not as Described", "Changed Requirements", "Delivery Issue"
    }

    check(
        r["Return_Status"].isin(allowed_statuses).all(),
        "Invalid return status"
    )
    check(
        r["Return_Reason"].isin(allowed_reasons).all(),
        "Invalid return reason"
    )

    request_dates = pd.to_datetime(r["Return_Request_Date"])
    completion_dates = pd.to_datetime(
        r["Return_Completion_Date"]
    )
    completed_mask = r["Return_Status"].eq("Completed")

    check(
        request_dates.le(pd.Timestamp(SNAPSHOT_DATE)).all(),
        "Return requested after snapshot"
    )
    check(
        completion_dates.dropna()
        .le(pd.Timestamp(SNAPSHOT_DATE)).all(),
        "Return completed after snapshot"
    )
    check(
        completion_dates.loc[completed_mask].notna().all(),
        "Completed return missing completion date"
    )
    check(
        completion_dates.loc[~completed_mask].isna().all(),
        "Non-completed return has completion date"
    )
    check(
        completion_dates.loc[completed_mask]
        .ge(request_dates.loc[completed_mask]).all(),
        "Return completed before request"
    )

    original_dates = pd.to_datetime(
        r["Order_Item_ID"]
        .map(item_order)
        .map(order_date)
    )
    delays = (request_dates - original_dates).dt.days
    check(
        delays.between(
            1, RETURN_REQUEST_WINDOW_DAYS
        ).all(),
        "Return request outside 30-day window"
    )

    reserved_quantities = defaultdict(int)
    refunded_by_item = defaultdict(lambda: ZERO)
    total_refunds = ZERO
    completed_returns = 0
    sla_breaches = 0

    for row in r.itertuples(index=False):
        item_id = row.Order_Item_ID
        check(
            item_completed[item_id],
            "Return linked to non-completed order"
        )

        qty = int(row.Return_Quantity)
        check(qty > 0, "Invalid return quantity")
        check(
            qty <= item_quantity[item_id],
            "Return exceeds purchased quantity"
        )

        if row.Return_Status != "Rejected":
            reserved_quantities[item_id] += qty

        refund = decimal_value(
            row.Refund_Amount_USD, "refund amount"
        )
        check(refund >= ZERO, "Negative refund")

        if row.Return_Status == "Completed":
            check(refund > ZERO, "Completed return without refund")
            refunded_by_item[item_id] += refund
            total_refunds += refund
            completed_returns += 1
        else:
            check(
                refund == ZERO,
                "Non-completed return has refund"
            )

    for item_id, qty in reserved_quantities.items():
        check(
            qty <= item_quantity[item_id],
            f"Excess reserved return quantity: {item_id}"
        )

    for item_id, refund in refunded_by_item.items():
        check(
            refund <= item_net[item_id],
            f"Refund exceeds line revenue: {item_id}"
        )

    processing_days = (
        completion_dates.loc[completed_mask]
        - request_dates.loc[completed_mask]
    ).dt.days

    sla_breaches = int(
        processing_days.gt(
            REFUND_PROCESSING_SLA_DAYS
        ).sum()
    )

    check(
        total_refunds <= net_total,
        "Total refunds exceed recognized net revenue"
    )

    print("Return Dates, Quantities and Refund Integrity: PASSED")
    print(f"  Completed Returns: {completed_returns:,}")
    print(f"  Completed Refunds: ${total_refunds:,.2f}")
    print(f"  Processing SLA Breaches: {sla_breaches:,}")
    print(
        f"  Net Revenue After Completed Refunds: "
        f"${net_total - total_refunds:,.2f}"
    )


def validate_targets(t):
    targets = t["sales_targets"]
    regions = t["regions"]

    months = pd.period_range(
        START_DATE, END_DATE, freq="M"
    )
    expected_pairs = {
        (month.start_time.date().isoformat(), region_id)
        for month in months
        for region_id in regions["Region_ID"]
    }

    actual_pairs = set(
        zip(targets["Target_Month"], targets["Region_ID"])
    )

    check(
        len(targets) == 144,
        "Expected 144 target records"
    )
    check(
        len(actual_pairs) == len(targets),
        "Duplicate Month-Region targets"
    )
    check(
        actual_pairs == expected_pairs,
        "Incomplete Month-Region coverage"
    )

    for amount in targets["Target_Revenue_USD"]:
        check(
            decimal_value(amount, "target amount") > ZERO,
            "Non-positive sales target"
        )

    print("36-Month x 4-Region Target Coverage: PASSED")


def main():
    print("\nNEXAMART — FINAL DATA QUALITY AUDIT")
    print("=" * 55)

    print("\n1. SOURCE TABLES")
    tables = load_tables()

    print("\n2. RELATIONSHIPS")
    validate_relationships(tables)

    print("\n3. MASTER DATA")
    validate_dimensions(tables)

    print("\n4. TRANSACTIONAL INTEGRITY")
    validate_orders_and_items(tables)

    print("\n5. FINANCIAL INTEGRITY")
    net, quantities, completed, revenue = validate_financials(
        tables
    )

    print("\n6. RETURNS AND REFUNDS")
    validate_returns(
        tables, net, quantities, completed, revenue
    )

    print("\n7. SALES TARGETS")
    validate_targets(tables)

    print("\n" + "=" * 55)
    print("ALL 9 SOURCE TABLES: VALIDATION PASSED")
    print("ALL 9 FOREIGN KEY RELATIONSHIPS: PASSED")
    print("NEXAMART FINAL DATA QUALITY AUDIT: PASSED")


if __name__ == "__main__":
    main()
