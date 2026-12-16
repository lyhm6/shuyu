#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将 data/raw 下的 Parquet 文件载入 DuckDB，并生成业务宽表视图与统计摘要。
输出：
    shuyu.duckdb   （只读查询引擎，约 200MB）
    data/dataset_summary.json
"""
import json
import os

import duckdb

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
RAW = os.path.join(BASE, "raw")
DB_PATH = os.path.join(ROOT, "shuyu.duckdb")

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

con = duckdb.connect(DB_PATH)
con.execute("SET threads TO 8;")

FILES = {
    "users": "users.parquet",
    "products": "products.parquet",
    "orders": "orders.parquet",
    "refunds": "refunds.parquet",
    "traffic_daily": "traffic_daily.parquet",
    "campaigns": "campaigns.parquet",
}
for tbl, f in FILES.items():
    path = os.path.join(RAW, f).replace("'", "''")
    con.execute(f"CREATE TABLE {tbl} AS SELECT * FROM read_parquet('{path}')")
    n = con.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0]
    print(f"  {tbl:<14} {n:>10,} rows")

# 业务宽表视图：订单 + 商品 + 用户，供分析查询直接使用
con.execute("""
CREATE OR REPLACE VIEW v_sales AS
SELECT
    o.order_id,
    o.order_time,
    o.order_date,
    o.user_id,
    o.product_id,
    p.product_name,
    p.category_l1,
    p.category_l2,
    p.brand,
    p.list_price,
    p.cost,
    o.quantity,
    o.unit_price,
    o.discount_amount,
    o.amount,
    o.status,
    o.channel,
    o.province,
    o.city,
    o.coupon_used,
    o.is_first_order,
    u.gender,
    u.age,
    u.age_group,
    u.member_level,
    u.source_channel
FROM orders o
LEFT JOIN products p ON o.product_id = p.product_id
LEFT JOIN users u ON o.user_id = u.user_id
""")

# 日期维度视图，便于按年月/星期分析
con.execute("""
CREATE OR REPLACE VIEW v_daily AS
SELECT
    order_date AS stat_date,
    EXTRACT(year FROM order_date) AS yr,
    EXTRACT(month FROM order_date) AS mon,
    strftime(order_date, '%Y-%m') AS ym,
    dayname(order_date) AS weekday_cn,
    count(*) FILTER (WHERE status = '已完成') AS paid_orders,
    round(sum(amount) FILTER (WHERE status = '已完成'), 2) AS gmv,
    count(DISTINCT user_id) FILTER (WHERE status = '已完成') AS buyers,
    round(sum(quantity) FILTER (WHERE status = '已完成'), 0) AS units
FROM orders
GROUP BY ALL
ORDER BY stat_date
""")

stats = {}
stats["tables"] = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in FILES}
stats["total_rows"] = sum(stats["tables"].values())
row = con.execute("""
SELECT round(sum(amount),2), count(*), count(DISTINCT user_id), round(avg(amount),2)
FROM orders WHERE status='已完成'
""").fetchone()
stats["gmv"] = float(row[0])
stats["paid_orders"] = int(row[1])
stats["buyers"] = int(row[2])
stats["aov"] = float(row[3])
stats["refund_orders"] = int(con.execute("SELECT count(*) FROM orders WHERE status='已退款'").fetchone()[0])
stats["refund_rate"] = round(stats["refund_orders"] / (stats["paid_orders"] + stats["refund_orders"]), 4)
stats["date_min"], stats["date_max"] = [str(x) for x in con.execute(
    "SELECT min(order_date), max(order_date) FROM orders").fetchone()]
stats["db_size_mb"] = round(os.path.getsize(DB_PATH) / 1024 / 1024, 1)

with open(os.path.join(BASE, "dataset_summary.json"), "w", encoding="utf-8") as f:
    json.dump(stats, f, ensure_ascii=False, indent=2)

print("\nDB:", DB_PATH)
print(json.dumps(stats, ensure_ascii=False, indent=2))
con.close()
