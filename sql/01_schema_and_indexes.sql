-- ============================================================================
-- SmartInventory Database - Schema Definition & Strategic Indexes
-- Target DBMS: Microsoft SQL Server (T-SQL)
-- ============================================================================

IF DB_ID(N'SmartInventory') IS NULL
    CREATE DATABASE SmartInventory;
GO

USE SmartInventory;
GO

-- ============================================================================
-- 1. Core Catalog & Supplier Tables
-- ============================================================================

CREATE TABLE Product (
    ProductID           INT IDENTITY(1,1) PRIMARY KEY,
    ProductName         NVARCHAR(100)  NOT NULL,
    Category            NVARCHAR(50)   NULL,
    UnitVolume          DECIMAL(10,4)  NOT NULL CHECK (UnitVolume > 0),
    UnitWeight          DECIMAL(10,3)  NULL     CHECK (UnitWeight > 0),
    CurrentSellingPrice DECIMAL(10,2)  NOT NULL CHECK (CurrentSellingPrice >= 0),
    ShelfLife           INT            NULL     CHECK (ShelfLife > 0),
    HoldingCost         DECIMAL(10,4)  NULL     CHECK (HoldingCost >= 0),
    Description         NVARCHAR(500)  NULL,
    IsActive            BIT            NOT NULL DEFAULT 1
);

CREATE TABLE Supplier (
    SupplierID      INT IDENTITY(1,1) PRIMARY KEY,
    SupplierName    NVARCHAR(100) NOT NULL,
    Email           NVARCHAR(100) NOT NULL UNIQUE,
    PhoneNumber     NVARCHAR(20)  NOT NULL,
    IsActive        BIT           NOT NULL DEFAULT 1,
    PaymentTermDays INT           NOT NULL DEFAULT 0 CHECK (PaymentTermDays >= 0),
    Country         NVARCHAR(50)  NOT NULL DEFAULT N'Türkiye',
    City            NVARCHAR(50)  NOT NULL,
    District        NVARCHAR(50)  NULL,
    PostalCode      NVARCHAR(10)  NULL,
    StreetAddress   NVARCHAR(250) NULL
);

CREATE TABLE SupplierProduct (
    ProductID        INT           NOT NULL,
    SupplierID       INT           NOT NULL,
    MinimumOrder     INT           NOT NULL CHECK (MinimumOrder > 0),
    MaximumOrder     INT           NULL,
    QuotedUnitPrice  DECIMAL(10,2) NOT NULL CHECK (QuotedUnitPrice > 0),
    ExpectedLeadTime INT           NOT NULL CHECK (ExpectedLeadTime >= 0),

    CONSTRAINT PK_SupplierProduct          PRIMARY KEY (ProductID, SupplierID),
    CONSTRAINT FK_SupplierProduct_Product  FOREIGN KEY (ProductID)  REFERENCES Product(ProductID),
    CONSTRAINT FK_SupplierProduct_Supplier FOREIGN KEY (SupplierID) REFERENCES Supplier(SupplierID),
    CONSTRAINT CK_SupplierProduct_MinMax   CHECK (MaximumOrder IS NULL OR MaximumOrder >= MinimumOrder)
);

-- ============================================================================
-- 2. Locations (Supertype / Subtype Pattern: Location -> Warehouse, Store)
-- ============================================================================

CREATE TABLE Location (
    LocationID      INT IDENTITY(1,1) PRIMARY KEY,
    LocationName    NVARCHAR(100) NOT NULL,
    LocationType    NVARCHAR(20)  NOT NULL CHECK (LocationType IN (N'Store', N'Warehouse')),
    StorageCapacity DECIMAL(10,2) NOT NULL CHECK (StorageCapacity > 0),
    PhoneNumber     NVARCHAR(20)  NULL,
    IsActive        BIT           NOT NULL DEFAULT 1,
    Country         NVARCHAR(50)  NOT NULL DEFAULT N'Türkiye',
    City            NVARCHAR(50)  NOT NULL,
    District        NVARCHAR(50)  NULL,
    PostalCode      NVARCHAR(10)  NULL,
    StreetAddress   NVARCHAR(250) NULL
);

CREATE TABLE Warehouse (
    LocationID           INT           NOT NULL,
    RefrigeratedCapacity DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (RefrigeratedCapacity >= 0),
    HandlingCost         DECIMAL(10,4) NOT NULL DEFAULT 0 CHECK (HandlingCost >= 0),

    CONSTRAINT PK_Warehouse          PRIMARY KEY (LocationID),
    CONSTRAINT FK_Warehouse_Location FOREIGN KEY (LocationID) REFERENCES Location(LocationID)
);

CREATE TABLE Store (
    LocationID  INT           NOT NULL,
    StoreType   NVARCHAR(50)  NULL,
    SalesArea   DECIMAL(10,2) NOT NULL CHECK (SalesArea > 0),
    OpeningTime TIME(0)       NOT NULL,
    ClosingTime TIME(0)       NOT NULL,

    CONSTRAINT PK_Store          PRIMARY KEY (LocationID),
    CONSTRAINT FK_Store_Location FOREIGN KEY (LocationID) REFERENCES Location(LocationID),
    CONSTRAINT CK_Store_Hours    CHECK (ClosingTime > OpeningTime)
);

-- ============================================================================
-- 3. Procurement & Logistics Tables
-- ============================================================================

CREATE TABLE PurchaseOrder (
    OrderID              INT IDENTITY(1,1) PRIMARY KEY,
    SupplierID           INT           NOT NULL,
    LocationID           INT           NOT NULL,
    OrderDate            DATE          NOT NULL DEFAULT CAST(GETDATE() AS DATE),
    ExpectedDeliveryDate DATE          NULL,
    OrderStatus          NVARCHAR(50)  NOT NULL DEFAULT N'Pending'
        CHECK (OrderStatus IN (N'Pending', N'Approved', N'PartiallyReceived', N'Completed', N'Cancelled')),
    Notes                NVARCHAR(300) NULL,

    CONSTRAINT FK_PurchaseOrder_Supplier FOREIGN KEY (SupplierID) REFERENCES Supplier(SupplierID),
    CONSTRAINT FK_PurchaseOrder_Location FOREIGN KEY (LocationID) REFERENCES Location(LocationID),
    CONSTRAINT CK_PurchaseOrder_Dates    CHECK (ExpectedDeliveryDate IS NULL OR ExpectedDeliveryDate >= OrderDate)
);

CREATE TABLE OrderProduct (
    OrderItemID     INT IDENTITY(1,1) PRIMARY KEY,
    OrderID         INT           NOT NULL,
    ProductID       INT           NOT NULL,
    OrderedQuantity INT           NOT NULL CHECK (OrderedQuantity > 0),
    AgreedUnitPrice DECIMAL(10,2) NOT NULL CHECK (AgreedUnitPrice > 0),
    DiscountRate    DECIMAL(5,4)  NOT NULL DEFAULT 0 CHECK (DiscountRate >= 0 AND DiscountRate < 1),
    LineTotal       AS CAST(OrderedQuantity * AgreedUnitPrice * (1 - DiscountRate) AS DECIMAL(12,2)) PERSISTED,

    CONSTRAINT FK_OrderProduct_PurchaseOrder FOREIGN KEY (OrderID)   REFERENCES PurchaseOrder(OrderID),
    CONSTRAINT FK_OrderProduct_Product       FOREIGN KEY (ProductID) REFERENCES Product(ProductID),
    CONSTRAINT UQ_OrderProduct_Order_Product UNIQUE (OrderID, ProductID)
);

CREATE TABLE Shipment (
    ShipmentID         INT IDENTITY(1,1) PRIMARY KEY,
    OrderID            INT           NOT NULL,
    DispatchDateTime   DATETIME2(0)  NOT NULL,
    ExpectedArrival    DATETIME2(0)  NOT NULL,
    ActualArrival      DATETIME2(0)  NULL,
    ShipmentStatus     NVARCHAR(50)  NOT NULL DEFAULT N'Preparing'
        CHECK (ShipmentStatus IN (N'Preparing', N'InTransit', N'Delivered', N'Cancelled')),
    TransportationCost DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (TransportationCost >= 0),
    TransitTime        AS DATEDIFF(HOUR, DispatchDateTime, ActualArrival) PERSISTED,
    DelayTime          AS DATEDIFF(HOUR, ExpectedArrival,  ActualArrival) PERSISTED,

    CONSTRAINT FK_Shipment_PurchaseOrder FOREIGN KEY (OrderID) REFERENCES PurchaseOrder(OrderID),
    CONSTRAINT CK_Shipment_ExpectedDate  CHECK (ExpectedArrival >= DispatchDateTime),
    CONSTRAINT CK_Shipment_ActualDate    CHECK (ActualArrival IS NULL OR ActualArrival >= DispatchDateTime)
);

CREATE TABLE ShipmentItem (
    ShipmentItemID   INT IDENTITY(1,1) PRIMARY KEY,
    ShipmentID       INT NOT NULL,
    OrderItemID      INT NOT NULL,
    ShippedQuantity  INT NOT NULL CHECK (ShippedQuantity > 0),
    ReceivedQuantity INT NOT NULL DEFAULT 0 CHECK (ReceivedQuantity >= 0),
    DamagedQuantity  INT NOT NULL DEFAULT 0 CHECK (DamagedQuantity >= 0),

    CONSTRAINT FK_ShipmentItem_Shipment          FOREIGN KEY (ShipmentID)  REFERENCES Shipment(ShipmentID),
    CONSTRAINT FK_ShipmentItem_OrderProduct      FOREIGN KEY (OrderItemID) REFERENCES OrderProduct(OrderItemID),
    CONSTRAINT CK_ShipmentItem_Quantity          CHECK (ReceivedQuantity + DamagedQuantity <= ShippedQuantity),
    CONSTRAINT UQ_ShipmentItem_Shipment_OrderItem UNIQUE (ShipmentID, OrderItemID)
);

-- ============================================================================
-- 4. Sales & Inventory Ledger Tables
-- ============================================================================

CREATE TABLE Sale (
    SaleID        INT IDENTITY(1,1) PRIMARY KEY,
    StoreID       INT          NOT NULL,
    SaleDateTime  DATETIME2(0) NOT NULL DEFAULT GETDATE(),
    PaymentMethod NVARCHAR(30) NOT NULL
        CHECK (PaymentMethod IN (N'Cash', N'CreditCard', N'DebitCard')),

    CONSTRAINT FK_Sale_Store FOREIGN KEY (StoreID) REFERENCES Store(LocationID)
);

CREATE TABLE SaleItem (
    SaleItemID       INT IDENTITY(1,1) PRIMARY KEY,
    SaleID           INT           NOT NULL,
    ProductID        INT           NOT NULL,
    SoldQuantity     INT           NOT NULL CHECK (SoldQuantity > 0),
    UnitSellingPrice DECIMAL(10,2) NOT NULL CHECK (UnitSellingPrice > 0),
    DiscountRate     DECIMAL(5,4)  NOT NULL DEFAULT 0 CHECK (DiscountRate >= 0 AND DiscountRate < 1),
    LineTotal        AS CAST(UnitSellingPrice * SoldQuantity * (1 - DiscountRate) AS DECIMAL(12,2)) PERSISTED,
    IsActive         BIT           NOT NULL DEFAULT 1,

    CONSTRAINT FK_SaleItem_Sale         FOREIGN KEY (SaleID)    REFERENCES Sale(SaleID),
    CONSTRAINT FK_SaleItem_Product      FOREIGN KEY (ProductID) REFERENCES Product(ProductID),
    CONSTRAINT UQ_SaleItem_Sale_Product UNIQUE (SaleID, ProductID)
);

CREATE TABLE Inventory (
    ProductID         INT          NOT NULL,
    LocationID        INT          NOT NULL,
    OnHandQuantity    INT          NOT NULL DEFAULT 0 CHECK (OnHandQuantity >= 0),
    ReservedQuantity  INT          NOT NULL DEFAULT 0 CHECK (ReservedQuantity >= 0),
    AvailableQuantity AS (OnHandQuantity - ReservedQuantity) PERSISTED,
    LastUpdated       DATETIME2(0) NOT NULL DEFAULT GETDATE(),

    CONSTRAINT PK_Inventory          PRIMARY KEY (ProductID, LocationID),
    CONSTRAINT FK_Inventory_Product  FOREIGN KEY (ProductID)  REFERENCES Product(ProductID),
    CONSTRAINT FK_Inventory_Location FOREIGN KEY (LocationID) REFERENCES Location(LocationID),
    CONSTRAINT CK_Inventory_Reserved CHECK (OnHandQuantity - ReservedQuantity >= 0)
);

CREATE TABLE StockMovement (
    MovementID       INT IDENTITY(1,1) PRIMARY KEY,
    ProductID        INT           NOT NULL,
    LocationID       INT           NOT NULL,
    MovementType     NVARCHAR(30)  NOT NULL
        CHECK (MovementType IN (N'Receipt', N'Sale', N'TransferIn',
               N'TransferOut', N'Damage', N'Adjustment', N'Return')),
    QuantityChange   INT           NOT NULL CHECK (QuantityChange <> 0),
    MovementDateTime DATETIME2(0)  NOT NULL DEFAULT GETDATE(),
    Notes            NVARCHAR(300) NULL,

    CONSTRAINT FK_StockMovement_Product  FOREIGN KEY (ProductID)  REFERENCES Product(ProductID),
    CONSTRAINT FK_StockMovement_Location FOREIGN KEY (LocationID) REFERENCES Location(LocationID),
    CONSTRAINT CK_StockMovement_Sign     CHECK (
        (MovementType IN (N'Receipt', N'TransferIn') AND QuantityChange > 0)
        OR (MovementType IN (N'Sale', N'TransferOut', N'Damage') AND QuantityChange < 0)
        OR (MovementType IN (N'Adjustment', N'Return'))
    )
);
GO

-- ============================================================================
-- 5. Strategic Nonclustered Indexes (Covering Analytics & Frequent Joins)
-- ============================================================================

CREATE NONCLUSTERED INDEX IX_StockMovement_Product_Location
ON StockMovement (ProductID, LocationID)
INCLUDE (QuantityChange);

CREATE NONCLUSTERED INDEX IX_Sale_Store_Date
ON Sale (StoreID, SaleDateTime);

CREATE NONCLUSTERED INDEX IX_SaleItem_Sale_Product
ON SaleItem (SaleID, ProductID)
INCLUDE (SoldQuantity, UnitSellingPrice, LineTotal);

CREATE NONCLUSTERED INDEX IX_Shipment_Order_Status
ON Shipment (OrderID, ShipmentStatus)
INCLUDE (DelayTime, TransportationCost);
GO