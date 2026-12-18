from src.db import get_engine
import pandas as pd
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 1000)

# CSV'yi bir SQL tablosu gibi (DataFrame olarak) belleğe al
df = pd.read_csv("data/simulated_demand_log.csv")

# Sütun isimlerini ve ilk 5 satırı gör (SQL'deki SELECT TOP 5 * gibi)
# print(df.columns.tolist())
# print(df.head())

# print("Total rows:", len(df)) # Satır sayısı
# print("Total demand:", df["demand_qty"].sum()) # Toplam talep miktarı.Yani demand_qty sütunundaki tüm değerlerin toplamı
# print("Total sold:", df["sold_qty"].sum()) # Toplam satış miktarı.Yani sold_qty sütunundaki tüm değerlerin toplamı
# print("Total lost sales:", df["lost_sales_qty"].sum()) # Stok yetersizliği sonucu oluşan toplam kayıp satışlar.
# print("Total spoiled stock:", df["spoiled_qty"].sum()) # STT'si geçmiş ürünler yüzünden oluşan stok kaybının toplamı.

# print(df.groupby("product_name")["lost_sales_qty"].sum().sort_values(ascending=False))
# print(df.groupby("product_name")["spoiled_qty"].sum().sort_values(ascending=False))

# weekend = df[df["is_weekend"] == 1]
# weekdays = df[df["is_weekend"] == 0]

# print("Weekend rows:", len(weekend))
# print("Weekday rows:", len(weekdays))
# print("Total lost sales on weekends:", weekend["lost_sales_qty"].sum())
# print("Mean of lost sales on weekends:", round(weekend["lost_sales_qty"].mean(),2))
# print("Total lost sales on weekdays:", weekdays["lost_sales_qty"].sum())
# print("Mean of lost sales on weekdays:", round(weekdays["lost_sales_qty"].mean(),2))
# print("Mean of all demand:", round(df["demand_qty"].mean(),2))

# demand_table = df.groupby(["product_name","is_weekend"])["demand_qty"].mean().round(2).unstack()
# demand_table["weekend_ratio"] = (demand_table[1] / demand_table[0]).round(2)
# print("Mean demand of different products grouped by weekends and weekdays:")
# print(demand_table.sort_values(by = "weekend_ratio" , ascending=False))

lost_sales_table = df.groupby(["product_name","is_weekend"])["lost_sales_qty"].mean().round(2).unstack()
lost_sales_table["weekend_ratio"] = (lost_sales_table[1] / lost_sales_table[0]).round(2)
print("Mean lost sales of different products grouped by weekends and weekdays:")
print(lost_sales_table.sort_values(by = "weekend_ratio", ascending=False))

summary = df.groupby("product_name").agg(total_demand = ("demand_qty","sum"),
                                         avg_demand = ("demand_qty","mean"),
                                         std_demand = ("demand_qty","std"),
                                         total_sold = ("sold_qty","sum"),
                                         total_lost = ("lost_sales_qty","sum"),
                                         total_spoiled = ("spoiled_qty","sum"),
                                         stockout_days = ("stockout_flag", "sum")).round(2)

summary["fill_rate_pct"] = (summary["total_sold"] / summary["total_demand"] * 100).round(2)
summary["cv_pct"] = (summary["std_demand"] / summary["avg_demand"] * 100).round(1)
print(summary.sort_values(by = ["fill_rate_pct"] and ["cv_pct"] , ascending=True))


engine = get_engine()
suppliers = pd.read_sql("SELECT * FROM dbo.vw_SupplierPerformance", engine)
suppliers["Cost_Per_Unit"] = (suppliers["TotalTransportCost"] / suppliers["TotalShipped"]).round(2)
print("\n--- Supplier Performance ---")
print(suppliers)



