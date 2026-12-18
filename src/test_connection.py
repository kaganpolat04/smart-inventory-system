import pandas as pd
from sqlalchemy import text
from src.db import detect_sql_driver, get_engine


VIEWS = [
    "vw_SaleSummary",
    "vw_LocationCapacityUtilization",
    "vw_PurchaseOrderSummary",
    "vw_InventoryAudit",
    "vw_SupplierPerformance",
]


def main() -> None:
    print(f"Detected ODBC Driver: {detect_sql_driver()}")
    engine = get_engine()

    with engine.connect() as conn:
        print("\n--- View Row Counts ---")
        for view in VIEWS:
            df = pd.read_sql(text(f"SELECT * FROM dbo.{view}"), conn)
            print(f"{view:<34} -> {len(df)} rows")

        print("\n--- Sample: vw_InventoryAudit ---")
        audit_df = pd.read_sql(text("SELECT * FROM dbo.vw_InventoryAudit"), conn)
        print(audit_df.to_string(index=False))

        print("\n--- Sample: vw_LocationCapacityUtilization ---")
        cap_df = pd.read_sql(text("SELECT * FROM dbo.vw_LocationCapacityUtilization"), conn)
        print(cap_df.to_string(index=False))


if __name__ == "__main__":
    main()