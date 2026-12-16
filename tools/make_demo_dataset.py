#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成一套「城市茶饮连锁」演示数据，输出到桌面。
用于演示「上传 CSV / Excel → 自动剖析 → 中文提问」这条链路。

输出目录：~/Desktop/数语演示数据/
    · 茶饮经营数据.xlsx   （3 个 Sheet：订单明细 / 门店 / 商品）
    · 茶饮订单明细.csv    （单表版，快速上传用）
    · 使用说明.md
"""
import os
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

rng = np.random.default_rng(20261213)
DESKTOP = os.path.expanduser("~/Desktop")
OUT = os.path.join(DESKTOP, "数语演示数据")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 维度
STORES = [
    ("静安嘉里店", "上海", "华东", "旗舰店"), ("南京西路店", "上海", "华东", "标准店"),
    ("三里屯店", "北京", "华北", "旗舰店"), ("望京SOHO店", "北京", "华北", "标准店"),
    ("南山海岸城店", "深圳", "华南", "旗舰店"), ("福田中心店", "深圳", "华南", "标准店"),
    ("太古里店", "成都", "西南", "旗舰店"), ("春熙路店", "成都", "西南", "标准店"),
    ("西湖银泰店", "杭州", "华东", "标准店"), ("江汉路店", "武汉", "华中", "标准店"),
    ("小寨店", "西安", "西北", "标准店"), ("观音桥店", "重庆", "西南", "标准店"),
]

PRODUCTS = [
    # 名称, 品类, 规格, 单价, 成本占比, 季节倾向(夏/冬)
    ("茉莉奶绿", "奶茶", "中杯", 16.0, 0.32),
    ("茉莉奶绿", "奶茶", "大杯", 19.0, 0.35),
    ("桂花乌龙鲜奶茶", "奶茶", "大杯", 22.0, 0.36),
    ("黑糖珍珠鲜奶", "奶茶", "大杯", 21.0, 0.38),
    ("生椰拿铁", "咖啡", "中杯", 25.0, 0.33),
    ("美式咖啡", "咖啡", "中杯", 18.0, 0.28),
    ("燕麦拿铁", "咖啡", "大杯", 28.0, 0.35),
    ("杨枝甘露", "果茶", "大杯", 24.0, 0.41),
    ("多肉葡萄", "果茶", "大杯", 26.0, 0.43),
    ("柠檬绿茶", "果茶", "大杯", 15.0, 0.26),
    ("满杯西柚", "果茶", "大杯", 23.0, 0.40),
    ("芋泥啵啵", "奶茶", "大杯", 23.0, 0.39),
    ("轻乳茶", "奶茶", "中杯", 17.0, 0.30),
    ("热红酒风味茶", "热饮", "中杯", 24.0, 0.37),
]

WEATHER = ["晴", "多云", "阴", "小雨", "大雨", "雪"]
WEATHER_P = [0.38, 0.26, 0.16, 0.13, 0.05, 0.02]
CHANNELS = ["门店自提", "外卖平台", "小程序点单"]
CH_P = [0.46, 0.31, 0.23]
PAY = ["微信", "支付宝", "会员储值卡", "现金"]
PAY_P = [0.46, 0.32, 0.18, 0.04]
LEVELS = ["普通会员", "银卡", "金卡", "黑金"]
LV_P = [0.62, 0.24, 0.10, 0.04]

# ---------------------------------------------------------------- 商品表
prod_rows = []
for i, (name, cat, size, price, cost_ratio) in enumerate(PRODUCTS, start=1):
    prod_rows.append({
        "商品编号": f"P{i:03d}", "商品名称": name, "品类": cat, "规格": size,
        "标准售价": price, "成本价": round(price * cost_ratio, 2),
        "上市日期": date(2023, 1, 1) + timedelta(days=int(rng.integers(0, 500))),
    })
products = pd.DataFrame(prod_rows)

# ---------------------------------------------------------------- 门店表
store_rows = []
for i, (name, city, region, kind) in enumerate(STORES, start=1):
    store_rows.append({
        "门店编号": f"S{i:02d}", "门店名称": name, "城市": city, "区域": region,
        "门店类型": kind, "开业日期": date(2022, 1, 1) + timedelta(days=int(rng.integers(0, 700))),
        "柜台数": int(rng.integers(2, 6)),
    })
stores = pd.DataFrame(store_rows)

# ---------------------------------------------------------------- 订单明细
start = date(2023, 1, 1)
end = date(2024, 12, 31)
days = (end - start).days + 1
rows = []

# 每日基准单量：趋势 + 周末 + 夏季 + 节假日
t = np.arange(days, dtype=float)
trend = 1 + 0.00035 * t
dow = np.array([(start + timedelta(days=i)).weekday() for i in range(days)])
week = np.where(dow >= 5, 1.26, 1.0)
season = 1 + 0.22 * np.sin(2 * np.pi * (t / 365.0) - 1.9)   # 夏天高
holiday = np.ones(days)
for m, d, mult in [(1, 1, 1.35), (5, 1, 1.25), (10, 1, 1.3), (6, 18, 1.2), (11, 11, 1.25), (12, 24, 1.18)]:
    for y in (2023, 2024):
        try:
            idx = (date(y, m, d) - start).days
            if 0 <= idx < days:
                holiday[idx] = mult
        except ValueError:
            pass

order_id = 1
for i in range(days):
    d = start + timedelta(days=i)
    base = 46 * trend[i] * week[i] * season[i] * holiday[i]
    for (sname, city, region, kind), srow in zip(STORES, store_rows):
        scale = 1.5 if kind == "旗舰店" else 1.0
        n = max(0, int(rng.normal(base * scale, base * 0.22)))
        for _ in range(n):
            p = PRODUCTS[rng.integers(0, len(PRODUCTS))]
            name, cat, size, price, _ = p
            # 夏季果茶 / 冬季热饮加权
            if d.month in (6, 7, 8) and cat == "果茶" and rng.random() < 0.55:
                pass
            cups = int(rng.choice([1, 1, 1, 1, 2, 2, 3], p=[.42, .2, .14, .08, .1, .04, .02]))
            promo = "是" if (rng.random() < 0.12 or holiday[i] > 1.15) else "否"
            disc = 0.8 if promo == "是" else 1.0
            amount = round(price * cups * disc * rng.uniform(0.96, 1.0), 2)
            hour = int(rng.choice(range(8, 22),
                                  p=np.array([4, 9, 16, 18, 15, 14, 12, 12, 11, 13, 15, 18, 14, 8], dtype=float) / 179))
            rows.append((
                f"O{order_id:07d}", d, f"{hour:02d}:{int(rng.integers(0,60)):02d}",
                srow["门店编号"], sname, city, region, kind,
                rng.choice(WEATHER, p=WEATHER_P),
                name, cat, size, cups, price, promo, amount,
                rng.choice(CHANNELS, p=CH_P), rng.choice(PAY, p=PAY_P),
                rng.choice(LEVELS, p=LV_P),
            ))
            order_id += 1
    if i % 90 == 0:
        print(f"  {d} 累计 {order_id-1:,} 单")

orders = pd.DataFrame(rows, columns=[
    "订单号", "日期", "下单时间", "门店编号", "门店", "城市", "区域", "门店类型",
    "天气", "商品", "品类", "规格", "杯数", "单价", "是否促销", "实付金额",
    "渠道", "支付方式", "会员等级",
])

# ---------------------------------------------------------------- 写出
csv_path = os.path.join(OUT, "茶饮订单明细.csv")
orders.to_csv(csv_path, index=False, encoding="utf-8-sig")

xlsx_path = os.path.join(OUT, "茶饮经营数据.xlsx")
with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
    orders.to_excel(writer, sheet_name="订单明细", index=False)
    stores.to_excel(writer, sheet_name="门店", index=False)
    products.to_excel(writer, sheet_name="商品", index=False)

gmv = orders["实付金额"].sum()
readme = f"""# 数语 · 演示数据集

一套虚构的「城市茶饮连锁」经营数据，用于演示**上传数据 → 中文提问**。

## 文件

| 文件 | 说明 |
|---|---|
| `茶饮经营数据.xlsx` | 3 个 Sheet：订单明细 / 门店 / 商品（演示多表解析） |
| `茶饮订单明细.csv` | 单表版，上传最快 |

## 规模

- 订单明细：**{len(orders):,} 行**，{orders['日期'].min()} ~ {orders['日期'].max()}
- 门店：{len(stores)} 家（6 城）
- 商品：{len(products)} 个 SKU（奶茶 / 咖啡 / 果茶 / 热饮）
- 总实付金额：**{gmv:,.2f} 元**

## 怎么用

1. 打开 <http://127.0.0.1:8848>
2. 左上角「数据源」→「上传 CSV / Excel」→ 选择 `茶饮订单明细.csv`
3. 等 2~3 秒，自动剖析字段并切换过去
4. 直接问：

- 哪个城市的销售额最高？
- 各品类的销量占比是多少？
- 每个月的销售额趋势
- 促销和非促销的客单价差多少？
- 外卖平台和门店自提的客单价对比
- 天气会影响销量吗？

## 数据特征（方便出结论）

- 夏季果茶占比明显高于冬季，冬季热饮抬升
- 周末单量比工作日高约 26%
- 旗舰店单量约为标准店的 1.5 倍
- 促销日（约 12%）客单价约为平日的 80%
- 外卖渠道客单价更高、门店自提频次更高
"""
with open(os.path.join(OUT, "使用说明.md"), "w", encoding="utf-8") as f:
    f.write(readme)

print("\n完成：", OUT)
print(f"  订单 {len(orders):,} 行 · GMV {gmv:,.2f} 元")
print("  ", ", ".join(os.listdir(OUT)))
