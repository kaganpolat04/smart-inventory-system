-- ============================================================================
-- SmartInventory Database - Analytical & Audit Views
-- ============================================================================

USE SmartInventory;
GO

-- 1. Transaction-level sales summary
CREATE OR ALTER VIEW vw_SaleSummary AS
SELECT
    s.SaleID,
    s.StoreID,
    l.LocationName AS StoreName,
    s.SaleDateTime,
    s.PaymentMethod,
    COUNT(si.ProductID) AS DifferentItems,
    ISNULL(SUM(si.LineTotal), 0) AS TotalAmount
FROM Sale s
LEFT JOIN SaleItem si
    ON s.SaleID = si.SaleID AND si.IsActive = 1
INNER JOIN Location l
    ON s.StoreID = l.LocationID
GROUP BY
    s.SaleID,
    s.StoreID,
    l.LocationName,
    s.SaleDateTime,
    s.PaymentMethod;
GO

-- 2. Physical storage capacity utilization per location
CREATE OR ALTER VIEW vw_LocationCapacityUtilization AS
SELECT
    l.LocationID,
    l.LocationName,
    l.LocationType,
    l.StorageCapacity,
    ISNULL(SUM(i.OnHandQuantity * p.UnitVolume), 0) AS UsedVolume,
    l.StorageCapacity - ISNULL(SUM(i.OnHandQuantity * p.UnitVolume), 0) AS RemainingCapacity,
    CAST(
        ISNULL(SUM(i.OnHandQuantity * p.UnitVolume), 0) * 100.0 / l.StorageCapacity
        AS DECIMAL(5,2)
    ) AS UtilizationPercent
FROM Location l
LEFT JOIN Inventory i
    ON l.LocationID = i.LocationID
LEFT JOIN Product p
    ON i.ProductID = p.ProductID
GROUP BY
    l.LocationID,
    l.LocationName,
    l.LocationType,
    l.StorageCapacity;
GO

-- 3. Purchase order totals and status overview
CREATE OR ALTER VIEW vw_PurchaseOrderSummary AS
SELECT
    po.OrderID,
    s.SupplierName,
    po.OrderDate,
    po.ExpectedDeliveryDate,
    po.OrderStatus,
    l.LocationName AS DestinationLocation,
    COUNT(op.OrderItemID) AS DifferentItems,
    ISNULL(SUM(op.LineTotal), 0) AS TotalAmount
FROM PurchaseOrder po
LEFT JOIN OrderProduct op
    ON po.OrderID = op.OrderID
INNER JOIN Supplier s
    ON po.SupplierID = s.SupplierID
INNER JOIN Location l
    ON po.LocationID = l.LocationID
GROUP BY
    po.OrderID,
    s.SupplierName,
    po.OrderDate,
    po.ExpectedDeliveryDate,
    po.OrderStatus,
    l.LocationName;
GO

-- 4. Reconciliation audit between Inventory snapshot and StockMovement ledger
CREATE OR ALTER VIEW vw_InventoryAudit AS
WITH MovementTotals AS (
    SELECT
        s.LocationID,
        s.ProductID,
        SUM(s.QuantityChange) AS LedgerTotal
    FROM StockMovement s
    GROUP BY s.LocationID, s.ProductID
)
SELECT
    COALESCE(mt.ProductID, i.ProductID) AS ProductID,
    COALESCE(mt.LocationID, i.LocationID) AS LocationID,
    p.ProductName,
    ISNULL(i.OnHandQuantity, 0) AS OnHandQuantity,
    ISNULL(mt.LedgerTotal, 0) AS LedgerTotal,
    ISNULL(i.OnHandQuantity, 0) - ISNULL(mt.LedgerTotal, 0) AS Difference
FROM Inventory i
FULL OUTER JOIN MovementTotals mt
    ON i.ProductID = mt.ProductID AND i.LocationID = mt.LocationID
INNER JOIN Product p
    ON p.ProductID = COALESCE(i.ProductID, mt.ProductID);
GO

-- 5. Supplier delivery reliability, transport cost, and damage rate metrics
CREATE OR ALTER VIEW vw_SupplierPerformance AS
WITH ShipmentItemTotals AS (
    SELECT
        s.ShipmentID,
        SUM(s.ShippedQuantity) AS TotalShipped,
        SUM(s.DamagedQuantity) AS TotalDamaged
    FROM ShipmentItem s
    GROUP BY s.ShipmentID
)
SELECT
    s.SupplierID,
    s.SupplierName,
    COUNT(sh.ShipmentID) AS DeliveredShipments,
    CAST(AVG(CAST(sh.DelayTime AS DECIMAL(10,2))) AS DECIMAL(10,2)) AS AvgDelayHours,
    ISNULL(SUM(sh.TransportationCost), 0) AS TotalTransportCost,
    ISNULL(SUM(si.TotalShipped), 0) AS TotalShipped,
    ISNULL(SUM(si.TotalDamaged), 0) AS TotalDamaged,
    CASE
        WHEN ISNULL(SUM(si.TotalShipped), 0) = 0 THEN NULL
        ELSE CAST(ISNULL(SUM(si.TotalDamaged), 0) * 100.0 / SUM(si.TotalShipped) AS DECIMAL(5,2))
    END AS DamageRatePercent
FROM Supplier s
LEFT JOIN PurchaseOrder po
    ON s.SupplierID = po.SupplierID
LEFT JOIN Shipment sh
    ON po.OrderID = sh.OrderID AND sh.ShipmentStatus = N'Delivered'
LEFT JOIN ShipmentItemTotals si
    ON sh.ShipmentID = si.ShipmentID
GROUP BY
    s.SupplierID,
    s.SupplierName;
GO