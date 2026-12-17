# SmartInventory System

Relational inventory, procurement, and sales management database built on **Microsoft SQL Server (T-SQL)**, designed as the transactional backbone for a Python-based demand simulation and linear programming optimization layer.

## Architecture Overview

- **Schema (`sql/01_schema_and_indexes.sql`):** 13 normalized tables covering product catalog, suppliers, supertype/subtype locations (`Location` -> `Store` / `Warehouse`), procurement (`PurchaseOrder`, `OrderProduct`), logistics (`Shipment`, `ShipmentItem`), sales (`Sale`, `SaleItem`), and dual inventory tracking (`Inventory` snapshot + `StockMovement` ledger). Includes persisted computed columns, `CHECK` constraints preventing negative stock, and 4 strategic covering indexes.
- **Analytical & Audit Views (`sql/02_views.sql`):**
  - `vw_SaleSummary`
  - `vw_LocationCapacityUtilization`
  - `vw_PurchaseOrderSummary`
  - `vw_InventoryAudit` (reconciles `Inventory` against `StockMovement`)
  - `vw_SupplierPerformance` (delivery delay, transport cost, damage rate)
- **Stored Procedures (`sql/03_stored_procedures.sql`):**
  - `sp_RecordSale`: Atomic sales recording with `UPDLOCK`, stock validation, `TRY/CATCH`, and automatic `ROLLBACK`.
- **Seed Data (`sql/04_seed_data.sql`):** Baseline products, suppliers, quotes, purchase orders, partial/full shipments, and initial store sale.

## Quick Setup (SQL Server)

Run the scripts in order on SQL Server Management Studio (SSMS):

1. `sql/01_schema_and_indexes.sql`
2. `sql/02_views.sql`
3. `sql/03_stored_procedures.sql`
4. `sql/04_seed_data.sql`

## Roadmap

- [x] Relational schema, constraints, computed columns, and covering indexes
- [x] Analytical & reconciliation audit views
- [x] Transactional stored procedures (`sp_RecordSale`)
- [ ] Python connectivity (`pyodbc` / `SQLAlchemy`) & multi-day sales simulation
- [ ] Statistical demand analysis & linear programming replenishment optimization