-- ============================================================================
-- SmartInventory Database - Initial Seed Data & Baseline Operations
-- Run on a freshly initialized schema (01 -> 02 -> 03 -> 04).
-- ============================================================================

USE SmartInventory;
GO

SET XACT_ABORT ON;

-- ============================================================================
-- 1. Products (IDs 1..10)
-- ============================================================================

INSERT INTO Product (ProductName, Category, UnitVolume, UnitWeight, CurrentSellingPrice, ShelfLife, HoldingCost, Description)
VALUES
    (N'Tam Yağlı Süt 1L',        N'Süt Ürünleri',           1.0000, 1.030,  42.50,    7, 0.2500, N'Günlük pastörize süt'),
    (N'Türk Kahvesi 250g',       N'İçecek',                 0.4500, 0.250, 155.00,  365, 0.1200, N'Orta kavrulmuş çekilmiş Türk kahvesi'),
    (N'Spagetti Makarna 500g',   N'Kuru Gıda',              0.6500, 0.500,  28.50,  540, 0.0400, N'Durum buğdayı spagetti makarna'),
    (N'Dana Kuşbaşı 500g',       N'Et & Şarküteri',         0.6500, 0.500, 340.00,    4, 0.8500, N'Taze paketli dana kuşbaşı, soğuk zincir'),
    (N'Tavuk Göğsü 1kg',         N'Et & Şarküteri',         1.2000, 1.000, 195.00,    5, 0.5500, N'Taze derisiz tavuk göğsü, soğuk zincir'),
    (N'Baldo Pirinç 1kg',        N'Kuru Gıda',              1.2500, 1.000,  78.00,  365, 0.0800, N'Yerli baldo pirinç'),
    (N'Taze Somon Fileto 500g',  N'Balık & Deniz Ürünleri', 0.7000, 0.500, 295.00,    3, 0.9000, N'Taze somon fileto, yüksek bozulma riski'),
    (N'Doğal Kaynak Suyu 1.5L',  N'İçecek',                 1.6000, 1.540,  14.00,  365, 0.0600, N'Tekli 1.5 litre pet şişe doğal kaynak suyu'),
    (N'Yumurta 30 Adet (L Boy)', N'Kahvaltılık',            4.5000, 1.850, 165.00,   28, 0.3500, N'30 adet L boy yumurta viyolü, kırılgan ürün'),
    (N'Kağıt Havlu 12 Rulo',     N'Ev & Temizlik',         18.0000, 1.100, 185.00, NULL, 0.4500, N'Çift katlı 12 rulo kağıt havlu, yüksek hacimli');

-- ============================================================================
-- 2. Suppliers (IDs 1..3)
-- ============================================================================

INSERT INTO Supplier (SupplierName, Email, PhoneNumber, PaymentTermDays, City, District, PostalCode, StreetAddress)
VALUES
    (N'Marmara Genel Tedarik A.Ş.',        N'satis@marmaratedarik.com.tr',   N'+90 212 555 10 20', 30, N'İstanbul', N'Bayrampaşa', N'34040', N'Mega Center Gıda Sitesi B Blok No:14'),
    (N'Ege Soğuk Zincir & Taze Gıda Ltd.', N'siparis@egesogukzincir.com.tr', N'+90 224 555 30 40', 15, N'Bursa',    N'Nilüfer',    N'16140', N'Nilüfer Organize Sanayi Bölgesi 12. Cadde No:8'),
    (N'Anadolu Toptan Dağıtım A.Ş.',       N'ticaret@anadolutoptan.com.tr',  N'+90 262 555 50 60', 45, N'Kocaeli',  N'Gebze',      N'41400', N'Gebze Lojistik Merkezi D Blok No:22');

-- ============================================================================
-- 3. Supplier-Product Catalog Quotes
-- ============================================================================

INSERT INTO SupplierProduct (ProductID, SupplierID, MinimumOrder, MaximumOrder, QuotedUnitPrice, ExpectedLeadTime)
VALUES
    -- 1: Tam Yağlı Süt 1L
    (1, 1,  20,  200,  31.50, 2),
    (1, 2,  10,  150,  33.00, 1),
    -- 2: Türk Kahvesi 250g
    (2, 1,  10,  120, 112.00, 2),
    (2, 3,  40,  500, 104.50, 4),
    -- 3: Spagetti Makarna 500g
    (3, 1,  25,  300,  19.25, 2),
    (3, 3,  80, 1000,  17.50, 4),
    -- 4: Dana Kuşbaşı 500g
    (4, 1,  10,   60, 258.00, 2),
    (4, 2,   5,   80, 268.50, 1),
    -- 5: Tavuk Göğsü 1kg
    (5, 1,  15,  100, 142.00, 2),
    (5, 2,   8,  120, 148.00, 1),
    -- 6: Baldo Pirinç 1kg
    (6, 1,  20,  250,  56.50, 2),
    (6, 3,  60,  800,  52.00, 5),
    -- 7: Taze Somon Fileto 500g (cold-chain specialist only)
    (7, 2,   5,   50, 224.00, 1),
    -- 8: Doğal Kaynak Suyu 1.5L
    (8, 1,  48,  600,   8.75, 2),
    (8, 3, 144, NULL,   7.60, 4),
    -- 9: Yumurta 30 Adet (all three suppliers)
    (9, 1,  10,  100, 122.00, 2),
    (9, 2,   6,   80, 127.50, 1),
    (9, 3,  30,  200, 115.00, 4),
    -- 10: Kağıt Havlu 12 Rulo
    (10, 1, 10,   80, 132.00, 3),
    (10, 3, 30, NULL, 121.50, 5);

-- ============================================================================
-- 4. Locations & Store (LocationID = 1)
-- ============================================================================

INSERT INTO Location (LocationName, LocationType, StorageCapacity, PhoneNumber, City, District, PostalCode, StreetAddress)
VALUES (N'Merkez Şube Market', N'Store', 2500.00, N'+90 216 555 70 80', N'İstanbul', N'Kadıköy', N'34710', N'Caferağa Mah. Moda Cad. No:42');

INSERT INTO Store (LocationID, StoreType, SalesArea, OpeningTime, ClosingTime)
VALUES (1, N'Süpermarket', 220.50, '08:30:00', '22:00:00');

-- ============================================================================
-- 5. Purchase Orders (IDs 1..4) & Line Items
-- ============================================================================

INSERT INTO PurchaseOrder (SupplierID, LocationID, OrderDate, ExpectedDeliveryDate, OrderStatus, Notes)
VALUES
    (1, 1, '2026-12-01', '2026-12-04', N'Approved', N'İlk açılış stoku siparişi'),
    (2, 1, '2026-12-02', '2026-12-03', N'Approved', N'Taze et, tavuk ve balık soğuk zincir siparişi'),
    (3, 1, '2026-12-02', '2026-12-07', N'Pending',  N'Kuru gıda ve su toplu alım siparişi'),
    (1, 1, '2026-12-05', '2026-12-07', N'Pending',  N'Hafta sonu süt ve kahve takviye siparişi');

INSERT INTO OrderProduct (OrderID, ProductID, OrderedQuantity, AgreedUnitPrice, DiscountRate)
VALUES
    -- Order 1: Marmara Genel Tedarik (OrderItemIDs 1, 2, 3)
    (1,  1,  60,  31.00, 0.0000),
    (1,  9,  30, 122.00, 0.0000),
    (1, 10,  20, 132.00, 0.0500),
    -- Order 2: Ege Soğuk Zincir
    (2,  4,  15, 268.50, 0.0000),
    (2,  5,  25, 145.00, 0.0000),
    (2,  7,  12, 224.00, 0.0000),
    -- Order 3: Anadolu Toptan
    (3,  2,  40, 104.50, 0.0300),
    (3,  3, 100,  17.50, 0.0000),
    (3,  6,  60,  52.00, 0.0200),
    (3,  8, 160,   7.60, 0.0000),
    -- Order 4: Marmara Genel Tedarik
    (4,  1,  40,  31.50, 0.0000),
    (4,  2,  15, 112.00, 0.0000);

-- ============================================================================
-- 6. Baseline Operations: Partial Shipment #1 (PO #1)
-- ============================================================================

BEGIN TRANSACTION;

    INSERT INTO Shipment (OrderID, DispatchDateTime, ExpectedArrival, ActualArrival, ShipmentStatus, TransportationCost)
    VALUES (1, '2026-12-02 08:00:00', '2026-12-03 14:00:00', '2026-12-03 13:00:00', N'Delivered', 450.00);

    INSERT INTO ShipmentItem (ShipmentID, OrderItemID, ShippedQuantity, ReceivedQuantity, DamagedQuantity)
    VALUES
        (1, 1, 40, 40, 0),
        (1, 2, 30, 28, 2);

    INSERT INTO Inventory (ProductID, LocationID, OnHandQuantity)
    VALUES
        (1, 1, 40),
        (9, 1, 28);

    INSERT INTO StockMovement (ProductID, LocationID, MovementType, QuantityChange, MovementDateTime, Notes)
    VALUES
        (1, 1, N'Receipt', 40, '2026-12-03 13:00:00', N'PO #1 - Shipment #1 mal kabulü'),
        (9, 1, N'Receipt', 28, '2026-12-03 13:00:00', N'PO #1 - Shipment #1 mal kabulü (2 hasarlı hariç)');

    UPDATE PurchaseOrder
    SET OrderStatus = N'PartiallyReceived'
    WHERE OrderID = 1;

COMMIT TRANSACTION;

-- ============================================================================
-- 7. Baseline Operations: Final Shipment #2 (PO #1 -> Completed)
-- ============================================================================

BEGIN TRANSACTION;

    INSERT INTO Shipment (OrderID, DispatchDateTime, ExpectedArrival, ActualArrival, ShipmentStatus, TransportationCost)
    VALUES (1, '2026-12-03 09:00:00', '2026-12-04 12:00:00', '2026-12-04 17:00:00', N'Delivered', 320.00);

    INSERT INTO ShipmentItem (ShipmentID, OrderItemID, ShippedQuantity, ReceivedQuantity, DamagedQuantity)
    VALUES
        (2, 1, 20, 20, 0),
        (2, 3, 20, 20, 0);

    UPDATE Inventory
    SET OnHandQuantity = OnHandQuantity + 20,
        LastUpdated    = GETDATE()
    WHERE ProductID = 1 AND LocationID = 1;

    INSERT INTO Inventory (ProductID, LocationID, OnHandQuantity)
    VALUES (10, 1, 20);

    INSERT INTO StockMovement (ProductID, LocationID, MovementType, QuantityChange, MovementDateTime, Notes)
    VALUES
        (1,  1, N'Receipt', 20, '2026-12-04 17:00:00', N'PO #1 - Shipment #2 mal kabulü'),
        (10, 1, N'Receipt', 20, '2026-12-04 17:00:00', N'PO #1 - Shipment #2 mal kabulü');

    UPDATE PurchaseOrder
    SET OrderStatus = N'Completed'
    WHERE OrderID = 1;

COMMIT TRANSACTION;

-- ============================================================================
-- 8. Baseline Operations: Multi-Item Store Sale #1
-- ============================================================================

BEGIN TRANSACTION;

    INSERT INTO Sale (StoreID, SaleDateTime, PaymentMethod)
    VALUES (1, '2026-12-05 11:30:00', N'CreditCard');

    INSERT INTO SaleItem (SaleID, ProductID, SoldQuantity, UnitSellingPrice, DiscountRate)
    VALUES
        (1,  1, 3,  42.50, 0.0000),
        (1,  9, 1, 165.00, 0.0000),
        (1, 10, 2, 185.00, 0.1000);

    UPDATE Inventory
    SET OnHandQuantity = OnHandQuantity - 3, LastUpdated = GETDATE()
    WHERE ProductID = 1 AND LocationID = 1;

    UPDATE Inventory
    SET OnHandQuantity = OnHandQuantity - 1, LastUpdated = GETDATE()
    WHERE ProductID = 9 AND LocationID = 1;

    UPDATE Inventory
    SET OnHandQuantity = OnHandQuantity - 2, LastUpdated = GETDATE()
    WHERE ProductID = 10 AND LocationID = 1;

    INSERT INTO StockMovement (ProductID, LocationID, MovementType, QuantityChange, MovementDateTime, Notes)
    VALUES
        (1,  1, N'Sale', -3, '2026-12-05 11:30:00', N'Sale #1 - Tam Yağlı Süt 1L'),
        (9,  1, N'Sale', -1, '2026-12-05 11:30:00', N'Sale #1 - Yumurta 30 Adet'),
        (10, 1, N'Sale', -2, '2026-12-05 11:30:00', N'Sale #1 - Kağıt Havlu 12 Rulo');

COMMIT TRANSACTION;
GO

-- ============================================================================
-- 9. Post-Seed Verification (Expected: Difference = 0 for all rows)
-- ============================================================================
-- SELECT * FROM vw_InventoryAudit;
-- SELECT * FROM vw_SupplierPerformance;
-- SELECT * FROM vw_LocationCapacityUtilization;
