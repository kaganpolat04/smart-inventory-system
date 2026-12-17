-- ============================================================================
-- SmartInventory Database - Transactional Stored Procedures
-- ============================================================================

USE SmartInventory;
GO

-- Atomically records a single-item store sale, decrements inventory,
-- and writes the corresponding StockMovement ledger entry.
CREATE OR ALTER PROCEDURE sp_RecordSale
    @StoreID       INT,
    @ProductID     INT,
    @Quantity      INT,
    @PaymentMethod NVARCHAR(30),
    @SaleDate      DATETIME2(0) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @CurrentStock INT;
    DECLARE @UnitPrice    DECIMAL(10,2);
    DECLARE @NewSaleID    INT;

    SET @SaleDate = ISNULL(@SaleDate, GETDATE());

    BEGIN TRY
        IF @Quantity <= 0
            THROW 50001, N'Sale quantity must be greater than zero.', 1;

        BEGIN TRANSACTION;

            SELECT @CurrentStock = i.AvailableQuantity
            FROM Inventory i WITH (UPDLOCK)
            WHERE i.LocationID = @StoreID AND i.ProductID = @ProductID;

            SELECT @UnitPrice = p.CurrentSellingPrice
            FROM Product p
            WHERE p.ProductID = @ProductID;

            IF @UnitPrice IS NULL
                THROW 50003, N'Product not found.', 1;

            IF @CurrentStock IS NULL OR @CurrentStock < @Quantity
                THROW 50002, N'Insufficient available stock.', 1;

            INSERT INTO Sale (StoreID, SaleDateTime, PaymentMethod)
            VALUES (@StoreID, @SaleDate, @PaymentMethod);

            SET @NewSaleID = SCOPE_IDENTITY();

            INSERT INTO SaleItem (SaleID, ProductID, SoldQuantity, UnitSellingPrice)
            VALUES (@NewSaleID, @ProductID, @Quantity, @UnitPrice);

            UPDATE Inventory
            SET OnHandQuantity = OnHandQuantity - @Quantity,
                LastUpdated    = GETDATE()
            WHERE LocationID = @StoreID AND ProductID = @ProductID;

            INSERT INTO StockMovement (ProductID, LocationID, MovementType, QuantityChange, MovementDateTime, Notes)
            VALUES (@ProductID, @StoreID, N'Sale', -@Quantity, @SaleDate, CONCAT(N'Sale #', @NewSaleID));

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;

        THROW;
    END CATCH;
END;
GO