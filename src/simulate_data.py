from __future__ import annotations

from collections import defaultdict, deque
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text

from src.db import get_engine, get_pyodbc_connection

# ============================================================================
# Simulation Configuration (Reproducible)
# ============================================================================
SEED = 42
STORE_ID = 1
START_DATE = date(2026, 12, 6)  # Right after seed baseline (2026-12-05)
NUM_DAYS = 90
CAPACITY_BUFFER_RATIO = 0.90  # Keep active + in-transit volume <= 90% capacity
SIM_TAG = "[SIM]"
LOG_PATH = Path(__file__).resolve().parent.parent / "data" / "simulated_demand_log.csv"

# Base weekday Poisson demand (lambda) and weekend multiplier per ProductID
DEMAND_PARAMS: dict[int, tuple[float, float]] = {
    1: (11.0, 1.35),  # Tam Yağlı Süt 1L
    2: (3.5, 1.25),   # Türk Kahvesi 250g
    3: (7.5, 1.20),   # Spagetti Makarna 500g
    4: (3.8, 1.55),   # Dana Kuşbaşı 500g
    5: (6.0, 1.45),   # Tavuk Göğsü 1kg
    6: (3.2, 1.20),   # Baldo Pirinç 1kg
    7: (2.8, 1.60),   # Taze Somon Fileto 500g
    8: (18.0, 1.35),  # Doğal Kaynak Suyu 1.5L
    9: (3.6, 1.40),   # Yumurta 30 Adet (kırılgan)
    10: (2.6, 1.25),  # Kağıt Havlu 12 Rulo (yüksek hacimli)
}

# Supplier operational profiles (delay hours, damage rate, transport cost TL)
SUPPLIER_PROFILES: dict[int, dict[str, Any]] = {
    1: {  # Marmara Genel Tedarik (balanced)
        "on_time_prob": 0.65,
        "on_time_range": (-3, 3),
        "late_range": (3, 20),
        "damage_prob": 0.015,
        "transport_base": (320.0, 480.0),
    },
    2: {  # Ege Soğuk Zincir (fast, reliable, pricier)
        "on_time_prob": 0.85,
        "on_time_range": (-2, 3),
        "late_range": (3, 10),
        "damage_prob": 0.012,
        "transport_base": (560.0, 780.0),
    },
    3: {  # Anadolu Toptan (cheap bulk, slower, noisier)
        "on_time_prob": 0.45,
        "on_time_range": (-2, 5),
        "late_range": (6, 36),
        "damage_prob": 0.032,
        "transport_base": (460.0, 690.0),
    },
}

PAYMENT_METHODS = ["CreditCard", "DebitCard", "Cash"]
PAYMENT_PROBS = [0.55, 0.25, 0.20]


def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def fmt_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def sample_delay_hours(rng: np.random.Generator, supplier_id: int) -> int:
    prof = SUPPLIER_PROFILES[supplier_id]
    if rng.random() < prof["on_time_prob"]:
        low, high = prof["on_time_range"]
    else:
        low, high = prof["late_range"]
    return int(rng.integers(low, high + 1))


def sample_damage_qty(
    rng: np.random.Generator, supplier_id: int, product_id: int, shipped_qty: int
) -> int:
    base_p = SUPPLIER_PROFILES[supplier_id]["damage_prob"]
    # Eggs are marked fragile in the catalog
    p = min(0.12, base_p * 2.5) if product_id == 9 else base_p
    return int(rng.binomial(shipped_qty, p))


def sample_transport_cost(
    rng: np.random.Generator, supplier_id: int, total_volume: float
) -> float:
    low, high = SUPPLIER_PROFILES[supplier_id]["transport_base"]
    variable = 0.35 * total_volume
    return round(float(rng.uniform(low, high) + variable), 2)


def volume_discount_rate(qty: int, min_order: int) -> float:
    if qty >= 3 * min_order:
        return 0.05
    if qty >= 2 * min_order:
        return 0.03
    return 0.0


def load_reference_data(engine):
    with engine.connect() as conn:
        sim_count = conn.execute(
            text("SELECT COUNT(*) FROM dbo.PurchaseOrder WHERE Notes LIKE :tag"),
            {"tag": f"{SIM_TAG}%"},
        ).scalar_one()
        if sim_count > 0:
            raise RuntimeError(
                f"Found {sim_count} existing simulated purchase orders ({SIM_TAG}). "
                "Simulation stopped to prevent duplicate data. Re-initialize DB scripts "
                "(01 -> 02 -> 03 -> 04) if you want a fresh run."
            )

        products_df = pd.read_sql(
            text(
                """
                SELECT ProductID, ProductName, UnitVolume, CurrentSellingPrice,
                       ShelfLife, HoldingCost
                FROM dbo.Product
                WHERE IsActive = 1
                ORDER BY ProductID
                """
            ),
            conn,
        )
        quotes_df = pd.read_sql(
            text(
                """
                SELECT sp.ProductID, sp.SupplierID, sp.MinimumOrder, sp.MaximumOrder,
                       sp.QuotedUnitPrice, sp.ExpectedLeadTime
                FROM dbo.SupplierProduct sp
                INNER JOIN dbo.Supplier s ON sp.SupplierID = s.SupplierID
                WHERE s.IsActive = 1
                """
            ),
            conn,
        )
        capacity = float(
            conn.execute(
                text("SELECT StorageCapacity FROM dbo.Location WHERE LocationID = :loc"),
                {"loc": STORE_ID},
            ).scalar_one()
        )
        inv_df = pd.read_sql(
            text(
                """
                SELECT ProductID, OnHandQuantity
                FROM dbo.Inventory
                WHERE LocationID = :loc
                """
            ),
            conn,
            params={"loc": STORE_ID},
        )
        open_po_df = pd.read_sql(
            text(
                """
                SELECT po.OrderID, po.SupplierID, po.OrderDate, po.ExpectedDeliveryDate,
                       op.OrderItemID, op.ProductID, op.OrderedQuantity,
                       ISNULL(sh_sum.AlreadyShipped, 0) AS AlreadyShipped
                FROM dbo.PurchaseOrder po
                INNER JOIN dbo.OrderProduct op ON po.OrderID = op.OrderID
                LEFT JOIN (
                    SELECT OrderItemID, SUM(ShippedQuantity) AS AlreadyShipped
                    FROM dbo.ShipmentItem
                    GROUP BY OrderItemID
                ) sh_sum ON op.OrderItemID = sh_sum.OrderItemID
                WHERE po.LocationID = :loc
                  AND po.OrderStatus IN (N'Pending', N'Approved', N'PartiallyReceived')
                ORDER BY po.OrderID, op.OrderItemID
                """
            ),
            conn,
            params={"loc": STORE_ID},
        )

    products: dict[int, dict[str, Any]] = {}
    for _, row in products_df.iterrows():
        pid = int(row["ProductID"])
        products[pid] = {
            "name": str(row["ProductName"]),
            "unit_volume": float(row["UnitVolume"]),
            "selling_price": float(row["CurrentSellingPrice"]),
            "shelf_life": None if pd.isna(row["ShelfLife"]) else int(row["ShelfLife"]),
            "holding_cost": 0.0 if pd.isna(row["HoldingCost"]) else float(row["HoldingCost"]),
        }

    quotes_by_product: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for _, row in quotes_df.iterrows():
        quotes_by_product[int(row["ProductID"])].append(
            {
                "supplier_id": int(row["SupplierID"]),
                "min_order": int(row["MinimumOrder"]),
                "max_order": None if pd.isna(row["MaximumOrder"]) else int(row["MaximumOrder"]),
                "unit_price": float(row["QuotedUnitPrice"]),
                "lead_time": int(row["ExpectedLeadTime"]),
            }
        )

    on_hand: dict[int, int] = {pid: 0 for pid in products}
    for _, row in inv_df.iterrows():
        on_hand[int(row["ProductID"])] = int(row["OnHandQuantity"])

    return products, quotes_by_product, capacity, on_hand, open_po_df


def schedule_existing_open_pos(
    rng: np.random.Generator,
    open_po_df: pd.DataFrame,
    products: dict[int, dict[str, Any]],
) -> tuple[dict[date, list[dict[str, Any]]], dict[int, int], float]:
    pending_by_date: dict[date, list[dict[str, Any]]] = defaultdict(list)
    on_order_qty: dict[int, int] = defaultdict(int)
    on_order_vol = 0.0

    for order_id, grp in open_po_df.groupby("OrderID"):
        supplier_id = int(grp["SupplierID"].iloc[0])
        order_date = pd.to_datetime(grp["OrderDate"].iloc[0]).date()
        exp_raw = grp["ExpectedDeliveryDate"].iloc[0]
        expected_date = order_date + timedelta(days=2) if pd.isna(exp_raw) else pd.to_datetime(exp_raw).date()

        items = []
        for _, row in grp.iterrows():
            remaining = int(row["OrderedQuantity"]) - int(row["AlreadyShipped"])
            if remaining <= 0:
                continue
            pid = int(row["ProductID"])
            items.append(
                {
                    "order_item_id": int(row["OrderItemID"]),
                    "product_id": pid,
                    "shipped_qty": remaining,
                }
            )
            on_order_qty[pid] += remaining
            on_order_vol += remaining * products[pid]["unit_volume"]

        if not items:
            continue

        if expected_date < START_DATE:
            # Deliver overdue baseline cold-chain order on Day 0 morning
            dispatch_dt = datetime.combine(START_DATE - timedelta(days=1), time(9, 0))
            expected_dt = datetime.combine(START_DATE, time(9, 0))
            actual_dt = datetime.combine(START_DATE, time(10, 0))
        else:
            dispatch_dt = datetime.combine(order_date, time(9, 0))
            expected_dt = datetime.combine(expected_date, time(14, 0))
            delay_h = sample_delay_hours(rng, supplier_id)
            actual_dt = max(
                dispatch_dt + timedelta(hours=2),
                expected_dt + timedelta(hours=delay_h),
            )

        pending_by_date[actual_dt.date()].append(
            {
                "order_id": int(order_id),
                "supplier_id": supplier_id,
                "dispatch_dt": dispatch_dt,
                "expected_dt": expected_dt,
                "actual_dt": actual_dt,
                "items": items,
            }
        )

    return pending_by_date, on_order_qty, on_order_vol


def receive_shipment(
    conn_tx,
    rng: np.random.Generator,
    shipment_plan: dict[str, Any],
    products: dict[int, dict[str, Any]],
    on_hand: dict[int, int],
    on_order_qty: dict[int, int],
    fifo_lots: dict[int, deque[list[Any]]],
) -> tuple[int, int, float]:
    cursor = conn_tx.cursor()
    total_vol = sum(
        item["shipped_qty"] * products[item["product_id"]]["unit_volume"]
        for item in shipment_plan["items"]
    )
    transport_cost = sample_transport_cost(rng, shipment_plan["supplier_id"], total_vol)
    arrival_dt = shipment_plan["actual_dt"]
    arrival_str = fmt_dt(arrival_dt)

    cursor.execute(
        """
        INSERT INTO dbo.Shipment
            (OrderID, DispatchDateTime, ExpectedArrival, ActualArrival, ShipmentStatus, TransportationCost)
        OUTPUT INSERTED.ShipmentID
        VALUES (?, ?, ?, ?, N'Delivered', ?)
        """,
        shipment_plan["order_id"],
        fmt_dt(shipment_plan["dispatch_dt"]),
        fmt_dt(shipment_plan["expected_dt"]),
        arrival_str,
        transport_cost,
    )
    shipment_id = int(cursor.fetchone()[0])

    total_received = 0
    total_damaged = 0

    for item in shipment_plan["items"]:
        pid = item["product_id"]
        shipped_qty = item["shipped_qty"]
        damaged_qty = sample_damage_qty(rng, shipment_plan["supplier_id"], pid, shipped_qty)
        received_qty = shipped_qty - damaged_qty

        cursor.execute(
            """
            INSERT INTO dbo.ShipmentItem
                (ShipmentID, OrderItemID, ShippedQuantity, ReceivedQuantity, DamagedQuantity)
            VALUES (?, ?, ?, ?, ?)
            """,
            shipment_id,
            item["order_item_id"],
            shipped_qty,
            received_qty,
            damaged_qty,
        )

        if received_qty > 0:
            cursor.execute(
                """
                IF EXISTS (SELECT 1 FROM dbo.Inventory WHERE ProductID = ? AND LocationID = ?)
                    UPDATE dbo.Inventory
                    SET OnHandQuantity = OnHandQuantity + ?, LastUpdated = ?
                    WHERE ProductID = ? AND LocationID = ?;
                ELSE
                    INSERT INTO dbo.Inventory (ProductID, LocationID, OnHandQuantity, ReservedQuantity, LastUpdated)
                    VALUES (?, ?, ?, 0, ?);
                """,
                pid,
                STORE_ID,
                received_qty,
                arrival_str,
                pid,
                STORE_ID,
                pid,
                STORE_ID,
                received_qty,
                arrival_str,
            )

            note = f"{SIM_TAG} PO #{shipment_plan['order_id']} - Shipment #{shipment_id} mal kabulü"
            if damaged_qty > 0:
                note += f" ({damaged_qty} hasarlı hariç)"
            cursor.execute(
                """
                INSERT INTO dbo.StockMovement
                    (ProductID, LocationID, MovementType, QuantityChange, MovementDateTime, Notes)
                VALUES (?, ?, N'Receipt', ?, ?, ?)
                """,
                pid,
                STORE_ID,
                received_qty,
                arrival_str,
                note,
            )

            on_hand[pid] += received_qty
            shelf_life = products[pid]["shelf_life"]
            if shelf_life is not None:
                fifo_lots[pid].append([arrival_dt.date() + timedelta(days=shelf_life), received_qty])

        on_order_qty[pid] = max(0, on_order_qty[pid] - shipped_qty)
        total_received += received_qty
        total_damaged += damaged_qty

    cursor.execute(
        "UPDATE dbo.PurchaseOrder SET OrderStatus = N'Completed' WHERE OrderID = ?",
        shipment_plan["order_id"],
    )
    conn_tx.commit()
    return total_received, total_damaged, total_vol


def record_spoilage(
    conn_tx,
    pid: int,
    qty: int,
    sim_date: date,
) -> None:
    spoil_dt = fmt_dt(datetime.combine(sim_date, time(22, 15)))
    cursor = conn_tx.cursor()
    cursor.execute(
        """
        UPDATE dbo.Inventory
        SET OnHandQuantity = OnHandQuantity - ?, LastUpdated = ?
        WHERE ProductID = ? AND LocationID = ? AND OnHandQuantity >= ?
        """,
        qty,
        spoil_dt,
        pid,
        STORE_ID,
        qty,
    )
    if cursor.rowcount != 1:
        conn_tx.rollback()
        raise RuntimeError(f"Failed to apply spoilage of {qty} for ProductID={pid} on {sim_date}.")

    cursor.execute(
        """
        INSERT INTO dbo.StockMovement
            (ProductID, LocationID, MovementType, QuantityChange, MovementDateTime, Notes)
        VALUES (?, ?, N'Damage', ?, ?, ?)
        """,
        pid,
        STORE_ID,
        -qty,
        spoil_dt,
        f"{SIM_TAG} Son kullanma tarihi geçti (fire)",
    )
    conn_tx.commit()


def split_quantity_into_baskets(rng: np.random.Generator, total_qty: int) -> list[int]:
    if total_qty <= 2:
        return [total_qty]
    num_tx = int(rng.integers(1, min(4, total_qty) + 1))
    if num_tx == 1:
        return [total_qty]
    cuts = sorted(rng.choice(range(1, total_qty), size=num_tx - 1, replace=False))
    parts = [cuts[0]] + [cuts[i] - cuts[i - 1] for i in range(1, len(cuts))] + [total_qty - cuts[-1]]
    return [int(p) for p in parts]


def choose_supplier_quote(
    rng: np.random.Generator,
    pid: int,
    shelf_life: int | None,
    quotes: list[dict[str, Any]],
    remaining_volume: float,
    unit_volume: float,
) -> dict[str, Any] | None:
    feasible = [q for q in quotes if q["min_order"] * unit_volume <= remaining_volume]
    if not feasible:
        return None

    # Realistic supplier preference weights
    if shelf_life is not None and shelf_life <= 7:
        pref = {2: 0.70, 1: 0.30, 3: 0.05}
    else:
        pref = {3: 0.45, 1: 0.40, 2: 0.15}

    weights = np.array([pref.get(q["supplier_id"], 0.2) for q in feasible], dtype=float)
    weights /= weights.sum()
    idx = int(rng.choice(len(feasible), p=weights))
    return feasible[idx]


def place_purchase_order(
    conn_tx,
    rng: np.random.Generator,
    sim_date: date,
    pid: int,
    quote: dict[str, Any],
    order_qty: int,
) -> dict[str, Any]:
    supplier_id = quote["supplier_id"]
    lead_time = quote["lead_time"]
    expected_date = sim_date + timedelta(days=lead_time)
    discount = volume_discount_rate(order_qty, quote["min_order"])

    cursor = conn_tx.cursor()
    cursor.execute(
        """
        INSERT INTO dbo.PurchaseOrder
            (SupplierID, LocationID, OrderDate, ExpectedDeliveryDate, OrderStatus, Notes)
        OUTPUT INSERTED.OrderID
        VALUES (?, ?, ?, ?, N'Approved', ?)
        """,
        supplier_id,
        STORE_ID,
        fmt_date(sim_date),
        fmt_date(expected_date),
        f"{SIM_TAG} Otomatik stok yenileme (baseline kural)",
    )
    order_id = int(cursor.fetchone()[0])

    cursor.execute(
        """
        INSERT INTO dbo.OrderProduct
            (OrderID, ProductID, OrderedQuantity, AgreedUnitPrice, DiscountRate)
        OUTPUT INSERTED.OrderItemID
        VALUES (?, ?, ?, ?, ?)
        """,
        order_id,
        pid,
        order_qty,
        quote["unit_price"],
        discount,
    )
    order_item_id = int(cursor.fetchone()[0])
    conn_tx.commit()

    dispatch_dt = datetime.combine(sim_date, time(9, 0))
    expected_dt = datetime.combine(expected_date, time(14, 0))
    delay_h = sample_delay_hours(rng, supplier_id)
    actual_dt = max(
        dispatch_dt + timedelta(hours=2),
        expected_dt + timedelta(hours=delay_h),
    )

    return {
        "order_id": order_id,
        "supplier_id": supplier_id,
        "dispatch_dt": dispatch_dt,
        "expected_dt": expected_dt,
        "actual_dt": actual_dt,
        "items": [
            {
                "order_item_id": order_item_id,
                "product_id": pid,
                "shipped_qty": order_qty,
            }
        ],
    }


def main() -> None:
    rng = np.random.default_rng(SEED)
    engine = get_engine()

    products, quotes_by_product, capacity, on_hand, open_po_df = load_reference_data(engine)
    max_allowed_volume = capacity * CAPACITY_BUFFER_RATIO

    # Initialize FIFO expiry tracker for perishable items
    fifo_lots: dict[int, deque[list[Any]]] = defaultdict(deque)
    for pid, qty in on_hand.items():
        shelf_life = products[pid]["shelf_life"]
        if shelf_life is not None and qty > 0:
            fifo_lots[pid].append([START_DATE + timedelta(days=shelf_life), qty])

    pending_by_date, on_order_qty, on_order_vol = schedule_existing_open_pos(
        rng, open_po_df, products
    )

    conn_tx = get_pyodbc_connection()       # autocommit=False for multi-table transactions
    conn_sp = get_pyodbc_connection()
    conn_sp.autocommit = True               # sp_RecordSale manages its own BEGIN/COMMIT/ROLLBACK
    sp_cursor = conn_sp.cursor()

    daily_records: list[dict[str, Any]] = []
    totals = {
        "sales_tx": 0,
        "units_sold": 0,
        "units_lost": 0,
        "units_spoiled": 0,
        "units_received": 0,
        "units_damaged": 0,
        "pos_created": 0,
        "peak_util_pct": 0.0,
    }

    try:
        print(
            f"Starting {NUM_DAYS}-day simulation ({START_DATE} -> "
            f"{START_DATE + timedelta(days=NUM_DAYS - 1)}) with seed={SEED}..."
        )

        for day_idx in range(NUM_DAYS):
            sim_date = START_DATE + timedelta(days=day_idx)
            is_weekend = sim_date.weekday() >= 5
            # Mild seasonal wave across 90 days
            season_mult = 1.0 + 0.08 * np.sin(2.0 * np.pi * day_idx / 30.0)

            day_received: dict[int, int] = defaultdict(int)
            day_damaged: dict[int, int] = defaultdict(int)
            day_demand: dict[int, int] = defaultdict(int)
            day_sold: dict[int, int] = defaultdict(int)
            day_lost: dict[int, int] = defaultdict(int)
            day_spoiled: dict[int, int] = defaultdict(int)
            day_ordered: dict[int, int] = defaultdict(int)

            # 1) Receive scheduled shipments arriving today
            for plan in pending_by_date.pop(sim_date, []):
                rec, dmg, vol = receive_shipment(
                    conn_tx, rng, plan, products, on_hand, on_order_qty, fifo_lots
                )
                on_order_vol = max(0.0, on_order_vol - vol)
                totals["units_received"] += rec
                totals["units_damaged"] += dmg
                for item in plan["items"]:
                    day_received[item["product_id"]] += item["shipped_qty"]
                if dmg > 0:
                    day_damaged[plan["items"][0]["product_id"]] += dmg

            # 2) Generate daily Poisson sales and execute via sp_RecordSale
            for pid in sorted(products):
                base_lam, wknd_mult = DEMAND_PARAMS[pid]
                lam = base_lam * (wknd_mult if is_weekend else 1.0) * season_mult
                demand = int(rng.poisson(lam))
                fulfilled = min(demand, on_hand[pid])
                lost = demand - fulfilled

                day_demand[pid] = demand
                day_sold[pid] = fulfilled
                day_lost[pid] = lost
                totals["units_lost"] += lost

                if fulfilled > 0:
                    baskets = split_quantity_into_baskets(rng, fulfilled)
                    # Timestamps inside Store hours (08:35 - 21:44)
                    minutes = sorted(rng.integers(515, 1305, size=len(baskets)))
                    for b_qty, m in zip(baskets, minutes):
                        sale_dt = datetime.combine(
                            sim_date, time(int(m // 60), int(m % 60))
                        )
                        pay_method = str(rng.choice(PAYMENT_METHODS, p=PAYMENT_PROBS))
                        sp_cursor.execute(
                            """
                            EXEC dbo.sp_RecordSale
                                @StoreID = ?,
                                @ProductID = ?,
                                @Quantity = ?,
                                @PaymentMethod = ?,
                                @SaleDate = ?
                            """,
                            STORE_ID,
                            pid,
                            b_qty,
                            pay_method,
                            fmt_dt(sale_dt),
                        )
                        totals["sales_tx"] += 1

                    on_hand[pid] -= fulfilled
                    totals["units_sold"] += fulfilled

                    # Consume oldest perishable batches first (FIFO)
                    if products[pid]["shelf_life"] is not None:
                        rem = fulfilled
                        while rem > 0 and fifo_lots[pid]:
                            if fifo_lots[pid][0][1] <= rem:
                                rem -= fifo_lots[pid][0][1]
                                fifo_lots[pid].popleft()
                            else:
                                fifo_lots[pid][0][1] -= rem
                                rem = 0

            # 3) End-of-day shelf-life expiration check (spoilage)
            for pid in sorted(products):
                if products[pid]["shelf_life"] is None:
                    continue
                expired_qty = 0
                while fifo_lots[pid] and fifo_lots[pid][0][0] <= sim_date:
                    expired_qty += fifo_lots[pid].popleft()[1]

                expired_qty = min(expired_qty, on_hand[pid])
                if expired_qty > 0:
                    record_spoilage(conn_tx, pid, expired_qty, sim_date)
                    on_hand[pid] -= expired_qty
                    day_spoiled[pid] = expired_qty
                    totals["units_spoiled"] += expired_qty

            # 4) Naive baseline replenishment rule (for Phase 6 benchmark)
            used_vol = sum(on_hand[p] * products[p]["unit_volume"] for p in products)
            totals["peak_util_pct"] = max(totals["peak_util_pct"], (used_vol / capacity) * 100.0)

            for pid in sorted(products):
                base_lam, wknd_mult = DEMAND_PARAMS[pid]
                avg_daily = base_lam * (5.0 + 2.0 * wknd_mult) / 7.0
                shelf_life = products[pid]["shelf_life"]

                # Deliberately simple fixed ROP heuristic (no stochastic spike optimization)
                rop_days = 2.0 if (shelf_life is not None and shelf_life <= 7) else 4.0
                target_days = (
                    2.8
                    if (shelf_life is not None and shelf_life <= 4)
                    else 4.0
                    if (shelf_life is not None and shelf_life <= 7)
                    else 8.0
                    if (shelf_life is not None and shelf_life <= 30)
                    else 10.0
                )

                inv_position = on_hand[pid] + on_order_qty[pid]
                if inv_position > avg_daily * rop_days:
                    continue

                rem_vol = max_allowed_volume - (used_vol + on_order_vol)
                unit_vol = products[pid]["unit_volume"]
                quote = choose_supplier_quote(
                    rng, pid, shelf_life, quotes_by_product[pid], rem_vol, unit_vol
                )
                if quote is None:
                    continue

                raw_qty = int(np.ceil(avg_daily * target_days - inv_position))
                order_qty = max(quote["min_order"], raw_qty)
                if quote["max_order"] is not None:
                    order_qty = min(order_qty, quote["max_order"])

                max_by_vol = int(rem_vol // unit_vol)
                if max_by_vol < quote["min_order"]:
                    continue
                order_qty = min(order_qty, max_by_vol)

                new_plan = place_purchase_order(conn_tx, rng, sim_date, pid, quote, order_qty)
                pending_by_date[new_plan["actual_dt"].date()].append(new_plan)
                on_order_qty[pid] += order_qty
                on_order_vol += order_qty * unit_vol
                day_ordered[pid] = order_qty
                totals["pos_created"] += 1

            for pid in sorted(products):
                daily_records.append(
                    {
                        "sim_date": fmt_date(sim_date),
                        "day_of_week": sim_date.strftime("%a"),
                        "is_weekend": int(is_weekend),
                        "product_id": pid,
                        "product_name": products[pid]["name"],
                        "demand_qty": day_demand[pid],
                        "sold_qty": day_sold[pid],
                        "lost_sales_qty": day_lost[pid],
                        "spoiled_qty": day_spoiled[pid],
                        "received_qty": day_received[pid],
                        "ordered_qty": day_ordered[pid],
                        "closing_on_hand": on_hand[pid],
                        "on_order_qty": on_order_qty[pid],
                        "stockout_flag": int(day_lost[pid] > 0),
                    }
                )

        # Save uncensored demand & stockout benchmark log for Phase 6
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(daily_records).to_csv(LOG_PATH, index=False, encoding="utf-8-sig")

    finally:
        conn_tx.close()
        conn_sp.close()

    # ========================================================================
    # Post-Simulation Reconciliation & Analytics Verification
    # ========================================================================
    print("\n=== Simulation Summary ===")
    print(f"Sales transactions (sp_RecordSale): {totals['sales_tx']}")
    print(f"Units sold:                         {totals['units_sold']}")
    print(f"Units lost (stockouts):             {totals['units_lost']}")
    print(f"Units spoiled (expired):            {totals['units_spoiled']}")
    print(f"Units received (good):              {totals['units_received']}")
    print(f"Units damaged in transit:           {totals['units_damaged']}")
    print(f"Purchase orders created:            {totals['pos_created']}")
    print(f"Peak storage utilization:           {totals['peak_util_pct']:.2f}%")
    print(f"Demand benchmark CSV saved to:      {LOG_PATH}")

    with engine.connect() as conn:
        audit_df = pd.read_sql(text("SELECT * FROM dbo.vw_InventoryAudit"), conn)
        mismatches = int((audit_df["Difference"] != 0).sum())
        print(f"\n=== vw_InventoryAudit (Mismatches: {mismatches}) ===")
        print(audit_df.to_string(index=False))

        perf_df = pd.read_sql(text("SELECT * FROM dbo.vw_SupplierPerformance"), conn)
        print("\n=== vw_SupplierPerformance ===")
        print(perf_df.to_string(index=False))

        cap_df = pd.read_sql(text("SELECT * FROM dbo.vw_LocationCapacityUtilization"), conn)
        print("\n=== vw_LocationCapacityUtilization ===")
        print(cap_df.to_string(index=False))

    if mismatches != 0:
        raise RuntimeError(f"Audit mismatch detected in {mismatches} rows!")


if __name__ == "__main__":
    main()