#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「数语」数据集构建脚本
=====================
生成一个具备真实商业分布特征的中文电商经营数据集，用于自然语言数据分析智能体的演示与评测。

数据集规模（约 123 万行）：
    users        150,000   用户表
    products       2,000   商品表
    orders     1,200,000   订单明细（一行一个单品行）
    refunds        ~35,000   退款表
    traffic_daily    1,825   渠道日粒度流量表
    campaigns           12   营销活动表

设计要点：
1. 趋势项 + 星期效应 + 大促脉冲（618 / 双11 / 双12 / 年货节 …）叠加，形成可被
   时间序列分析发现的规律；
2. 用户复购服从偏好抽样（帕累托化），使留存 / 复购类指标出现真实长尾；
3. 价格服从分品类对数正态分布，退款率与品类、促销强相关；
4. 全套数据使用固定随机种子，可完全复现。

输出：
    data/raw/*.parquet
"""
import json
import os
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

SEED = 20261212
rng = np.random.default_rng(SEED)

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
os.makedirs(RAW, exist_ok=True)

START = date(2024, 1, 1)
END = date(2024, 12, 31)
DAYS = (END - START).days + 1
DAY_LIST = [START + timedelta(days=i) for i in range(DAYS)]

# ----------------------------------------------------------------------------
# 1. 基础维度
# ----------------------------------------------------------------------------
PROVINCES = {
    "广东": (["广州", "深圳", "东莞", "佛山", "珠海"], 11.5),
    "江苏": (["南京", "苏州", "无锡", "常州", "南通"], 8.2),
    "浙江": (["杭州", "宁波", "温州", "嘉兴", "金华"], 7.6),
    "山东": (["济南", "青岛", "烟台", "潍坊", "临沂"], 6.8),
    "河南": (["郑州", "洛阳", "南阳", "许昌"], 5.4),
    "四川": (["成都", "绵阳", "德阳", "宜宾"], 5.1),
    "上海": (["上海"], 4.9),
    "北京": (["北京"], 4.7),
    "湖北": (["武汉", "宜昌", "襄阳"], 3.9),
    "湖南": (["长沙", "株洲", "岳阳"], 3.7),
    "河北": (["石家庄", "唐山", "保定"], 3.5),
    "福建": (["福州", "厦门", "泉州"], 3.3),
    "安徽": (["合肥", "芜湖", "阜阳"], 3.1),
    "陕西": (["西安", "咸阳", "宝鸡"], 2.6),
    "辽宁": (["沈阳", "大连", "鞍山"], 2.4),
    "重庆": (["重庆"], 2.3),
    "江西": (["南昌", "赣州", "九江"], 2.1),
    "广西": (["南宁", "桂林", "柳州"], 2.0),
    "云南": (["昆明", "曲靖", "大理"], 1.8),
    "山西": (["太原", "大同", "临汾"], 1.6),
    "贵州": (["贵阳", "遵义"], 1.4),
    "黑龙江": (["哈尔滨", "大庆"], 1.2),
    "吉林": (["长春", "吉林"], 1.1),
    "天津": (["天津"], 1.1),
    "内蒙古": (["呼和浩特", "包头"], 0.9),
    "新疆": (["乌鲁木齐", "喀什"], 0.8),
    "甘肃": (["兰州", "天水"], 0.7),
    "海南": (["海口", "三亚"], 0.6),
    "宁夏": (["银川"], 0.4),
    "青海": (["西宁"], 0.3),
    "西藏": (["拉萨"], 0.15),
}
PROV_NAMES = list(PROVINCES)
PROV_W = np.array([PROVINCES[p][1] for p in PROV_NAMES], dtype=float)
PROV_W = PROV_W / PROV_W.sum()

CATEGORIES = {
    "数码家电": {"subs": ["手机通讯", "电脑办公", "影音娱乐", "智能家居", "厨房电器"],
                 "price": 1850, "share": 0.16, "refund": 0.018,
                 "brands": ["星野", "恒川", "极光", "云舟", "曜石"]},
    "服饰鞋包": {"subs": ["女装", "男装", "运动鞋", "箱包", "内衣"],
                 "price": 260, "share": 0.24, "refund": 0.062,
                 "brands": ["青梧", "拾光", "棉言", "行远", "南枝"]},
    "美妆个护": {"subs": ["护肤", "彩妆", "洗护", "香氛", "口腔护理"],
                 "price": 190, "share": 0.17, "refund": 0.031,
                 "brands": ["澄露", "芙洛", "白鹿", "花间", "素研"]},
    "食品生鲜": {"subs": ["休闲零食", "粮油调味", "生鲜果蔬", "乳品饮料", "茶饮咖啡"],
                 "price": 88, "share": 0.15, "refund": 0.026,
                 "brands": ["禾野", "山岚", "鲜屿", "谷雨", "拾穗"]},
    "家居日用": {"subs": ["家纺布艺", "收纳清洁", "厨具锅具", "灯具照明", "家装建材"],
                 "price": 150, "share": 0.12, "refund": 0.022,
                 "brands": ["素舍", "木苔", "白居", "简隅", "原屿"]},
    "母婴玩具": {"subs": ["奶粉辅食", "纸尿裤", "童装童鞋", "积木模型", "早教智能"],
                 "price": 210, "share": 0.07, "refund": 0.018,
                 "brands": ["小鹿", "果芽", "乖乖", "木马", "米朵"]},
    "运动户外": {"subs": ["健身器材", "户外露营", "骑行装备", "瑜伽普拉提", "球类运动"],
                 "price": 340, "share": 0.06, "refund": 0.035,
                 "brands": ["野径", "峰行", "疾风", "山野", "岚途"]},
    "图书文娱": {"subs": ["图书", "文具", "乐器", "潮玩手办", "桌游"],
                 "price": 72, "share": 0.03, "refund": 0.012,
                 "brands": ["知行", "墨白", "纸间", "拾趣", "方格"]},
}
CAT_NAMES = list(CATEGORIES)
CAT_SHARE = np.array([CATEGORIES[c]["share"] for c in CAT_NAMES])
CAT_SHARE = CAT_SHARE / CAT_SHARE.sum()

CHANNELS = ["APP", "微信小程序", "网页商城", "抖音直播", "线下门店"]
CH_W = np.array([0.38, 0.28, 0.12, 0.17, 0.05])
CH_W = CH_W / CH_W.sum()

MEMBER_LEVELS = ["普通会员", "银卡会员", "金卡会员", "钻石会员"]
MEMBER_W = np.array([0.55, 0.27, 0.14, 0.04])

SOURCES = ["自然搜索", "信息流广告", "私域社群", "内容种草", "线下地推"]

print("[1/6] 生成用户表 users ...")
N_USERS = 150_000
day_w = (np.arange(DAYS + 400, dtype=float) + 30.0) ** 1.35
day_w /= day_w.sum()
reg_offsets = rng.choice(DAYS + 400, size=N_USERS, p=day_w)
register_dates = [min(START - timedelta(days=400) + timedelta(days=int(o)), END) for o in reg_offsets]

prov_idx = rng.choice(len(PROV_NAMES), size=N_USERS, p=PROV_W)
cities = np.array([rng.choice(PROVINCES[p][0]) for p in [PROV_NAMES[i] for i in prov_idx]])
genders = rng.choice(["女", "男", "未知"], size=N_USERS, p=[0.58, 0.39, 0.03])
ages = np.clip(rng.normal(31, 8.5, N_USERS), 18, 68).astype(int)
levels = rng.choice(MEMBER_LEVELS, size=N_USERS, p=MEMBER_W)
sources = rng.choice(SOURCES, size=N_USERS, p=[0.34, 0.27, 0.21, 0.13, 0.05])

users = pd.DataFrame({
    "user_id": [f"U{i:07d}" for i in range(1, N_USERS + 1)],
    "register_date": register_dates,
    "gender": genders,
    "age": ages,
    "province": [PROV_NAMES[i] for i in prov_idx],
    "city": cities,
    "member_level": levels,
    "source_channel": sources,
})
users["age_group"] = pd.cut(users["age"], bins=[17, 24, 29, 34, 39, 49, 100],
                            labels=["18-24", "25-29", "30-34", "35-39", "40-49", "50+"]).astype(str)
users.to_parquet(os.path.join(RAW, "users.parquet"), index=False)

print("[2/6] 生成商品表 products ...")
N_PRODUCTS = 2_000
prod_cats = rng.choice(CAT_NAMES, size=N_PRODUCTS, p=CAT_SHARE)
rows = []
for i, cat in enumerate(prod_cats, start=1):
    meta = CATEGORIES[cat]
    sub = rng.choice(meta["subs"])
    list_price = round(float(meta["price"] * np.exp(rng.normal(0, 0.55))), 2)
    cost = round(float(list_price * rng.uniform(0.42, 0.68)), 2)
    launch = START - timedelta(days=int(rng.integers(10, 900)))
    rows.append({
        "product_id": f"P{i:05d}",
        "product_name": f"{rng.choice(meta['brands'])}{sub}{['Pro','Max','轻享版','经典款','臻选版','2024新款'][rng.integers(0, 6)]}",
        "category_l1": cat,
        "category_l2": sub,
        "brand": rng.choice(meta["brands"]),
        "list_price": list_price,
        "cost": cost,
        "launch_date": launch,
        "is_new": bool((END - launch).days <= 90),
    })
products = pd.DataFrame(rows)
products.to_parquet(os.path.join(RAW, "products.parquet"), index=False)

# ----------------------------------------------------------------------------
# 2. 订单（核心大表，完全向量化生成）
# ----------------------------------------------------------------------------
print("[3/6] 生成订单表 orders（百万级）...")
t = np.arange(DAYS, dtype=float)
base_curve = 2500 * (1 + 0.0016 * t) * (1 + 0.06 * np.sin(2 * np.pi * (t / 365.0) - 1.2))
dow = np.array([d.weekday() for d in DAY_LIST])
week_effect = np.where(dow >= 5, 1.10, 1.0)

campaign_defs = [
    ("年货节", date(2024, 1, 15), date(2024, 1, 28), 1.55, "平台S级"),
    ("38女王节", date(2024, 3, 5), date(2024, 3, 8), 1.35, "平台A级"),
    ("520宠粉节", date(2024, 5, 18), date(2024, 5, 20), 1.30, "平台A级"),
    ("618大促", date(2024, 6, 1), date(2024, 6, 20), 2.45, "平台S级"),
    ("818发烧节", date(2024, 8, 16), date(2024, 8, 18), 1.42, "平台A级"),
    ("99划算节", date(2024, 9, 7), date(2024, 9, 9), 1.33, "平台A级"),
    ("双11全球狂欢", date(2024, 10, 31), date(2024, 11, 11), 3.10, "平台S级"),
    ("双12年终盛典", date(2024, 12, 10), date(2024, 12, 12), 1.75, "平台A级"),
    ("黑五海外购", date(2024, 11, 28), date(2024, 11, 30), 1.38, "平台B级"),
    ("开学季", date(2024, 9, 1), date(2024, 9, 10), 1.18, "平台B级"),
    ("暑期清凉节", date(2024, 7, 10), date(2024, 7, 20), 1.15, "平台B级"),
    ("圣诞暖冬节", date(2024, 12, 20), date(2024, 12, 25), 1.22, "平台B级"),
]
camp_mult = np.ones(DAYS)
for name, s, e, mult, level in campaign_defs:
    for i, d in enumerate(DAY_LIST):
        if s <= d <= e:
            prog = (d - s).days / max(1, (e - s).days)
            camp_mult[i] = max(camp_mult[i], mult * (0.55 + 0.75 * prog ** 1.8))

# 每日每品类的深度折扣概率
daily_n = np.round(base_curve * week_effect * camp_mult).astype(int)
print(f"    计划订单行数：{daily_n.sum():,}")

user_pop = rng.pareto(1.6, N_USERS) + 1.0
user_p = user_pop / user_pop.sum()
prod_pop = rng.pareto(1.3, N_PRODUCTS) + 1.0
prod_p = prod_pop / prod_pop.sum()
prod_price = products["list_price"].values
prod_cat = products["category_l1"].values
cat_id_of_prod = np.array([CAT_NAMES.index(c) for c in prod_cat])
cat_mask = [np.where(cat_id_of_prod == i)[0] for i in range(len(CAT_NAMES))]
cat_local_p = [prod_p[m] / prod_p[m].sum() for m in cat_mask]
cat_refund = np.array([CATEGORIES[c]["refund"] for c in prod_cat])

hour_w = np.array([2, 1, 1, 1, 1, 2, 4, 8, 14, 20, 24, 26, 22, 19, 17, 16, 17, 20, 26, 30, 32, 28, 18, 9], dtype=float)
hour_w = hour_w / hour_w.sum()

cols = {k: [] for k in ["day", "uid", "pid", "qty", "unit", "disc", "amount", "hour",
                        "minute", "sec", "status", "channel"]}
oid_seq = 0
for di, n in enumerate(daily_n):
    if n <= 0:
        continue
    w = CAT_SHARE.copy()
    if camp_mult[di] > 1.8:
        w[CAT_NAMES.index("数码家电")] *= 1.45
        w[CAT_NAMES.index("美妆个护")] *= 1.25
        w = w / w.sum()
    days_c = np.full(n, di)
    uids = rng.choice(N_USERS, size=n, p=user_p)
    chs = rng.choice(len(CHANNELS), size=n, p=CH_W)
    hours = rng.choice(24, size=n, p=hour_w)
    minutes = rng.integers(0, 60, size=n)
    secs = rng.integers(0, 60, size=n)
    qty = rng.choice([1, 2, 3, 4], size=n, p=[0.78, 0.15, 0.05, 0.02])
    deep = camp_mult[di] > 1.3

    cat_pick = rng.choice(len(CAT_NAMES), size=n, p=w)
    pids = np.empty(n, dtype=np.int64)
    for ci in range(len(CAT_NAMES)):
        idxs = np.where(cat_pick == ci)[0]
        if len(idxs):
            pids[idxs] = rng.choice(cat_mask[ci], size=len(idxs), p=cat_local_p[ci])

    lp = prod_price[pids]
    depth = np.where(deep, rng.uniform(0.08, 0.34, n), rng.uniform(0.0, 0.12, n))
    unit = np.round(lp * (1 - depth), 2)
    amount = np.round(unit * qty, 2)
    ref_rate = cat_refund[pids] * (1.5 if deep else 1.0)
    r = rng.random(n)
    status = np.where(r < ref_rate, 1, np.where(r < ref_rate + 0.045, 2, 0))  # 1退款 2取消 0完成

    cols["day"].append(days_c)
    cols["uid"].append(uids)
    cols["pid"].append(pids)
    cols["qty"].append(qty)
    cols["unit"].append(unit)
    cols["disc"].append(np.round(amount * 0.06, 2))
    cols["amount"].append(amount)
    cols["hour"].append(hours)
    cols["minute"].append(minutes)
    cols["sec"].append(secs)
    cols["status"].append(status)
    cols["channel"].append(chs)

day_arr = np.concatenate(cols["day"])
uid_arr = np.concatenate(cols["uid"])
pid_arr = np.concatenate(cols["pid"])
n_total = len(day_arr)
print(f"    合计 {n_total:,} 行，开始组装 DataFrame ...")

order_time = pd.to_datetime(
    [datetime(2024, 1, 1) + timedelta(days=int(d)) for d in day_arr]
) + pd.to_timedelta(np.concatenate(cols["hour"]), unit="h") \
  + pd.to_timedelta(np.concatenate(cols["minute"]), unit="m") \
  + pd.to_timedelta(np.concatenate(cols["sec"]), unit="s")
status_code = np.concatenate(cols["status"])
status_map = np.array(["已完成", "已退款", "已取消"])
pay_time = order_time + pd.to_timedelta(rng.integers(10, 900, n_total), unit="s")
pay_time = pay_time.where(status_code != 2, pd.NaT)

orders = pd.DataFrame({
    "order_id": [f"O{i:09d}" for i in range(1, n_total + 1)],
    "user_id": np.char.add("U", np.char.zfill((uid_arr + 1).astype(str), 7)).astype(object),
    "product_id": np.char.add("P", np.char.zfill((pid_arr + 1).astype(str), 5)).astype(object),
    "quantity": np.concatenate(cols["qty"]),
    "unit_price": np.concatenate(cols["unit"]),
    "discount_amount": np.concatenate(cols["disc"]),
    "amount": np.concatenate(cols["amount"]),
    "order_time": order_time,
    "pay_time": pay_time,
    "status": status_map[status_code],
    "channel": np.array(CHANNELS, dtype=object)[np.concatenate(cols["channel"])],
    "coupon_used": rng.random(n_total) < 0.42,
    "is_first_order": rng.random(n_total) < 0.31,
})
orders["order_date"] = orders["order_time"].dt.date
orders["pay_date"] = orders["pay_time"].dt.date
orders["province"] = orders["user_id"].map(users.set_index("user_id")["province"])
orders["city"] = orders["user_id"].map(users.set_index("user_id")["city"])
orders = orders.sort_values("order_time", ignore_index=True)
orders.to_parquet(os.path.join(RAW, "orders.parquet"), index=False)
print(f"    订单行数：{len(orders):,}")

# ----------------------------------------------------------------------------
# 3. 退款表
# ----------------------------------------------------------------------------
print("[4/6] 生成退款表 refunds ...")
ref = orders[orders["status"] == "已退款"]
reasons = ["七天无理由", "商品质量问题", "尺码不合适", "发错货", "物流破损", "与描述不符", "不想要了"]
rw = np.array([0.38, 0.15, 0.14, 0.05, 0.08, 0.09, 0.11])
nr = len(ref)
refunds = pd.DataFrame({
    "refund_id": [f"R{i:06d}" for i in range(1, nr + 1)],
    "order_id": ref["order_id"].values,
    "user_id": ref["user_id"].values,
    "refund_amount": ref["amount"].values,
    "reason": rng.choice(reasons, size=nr, p=rw),
    "apply_time": ref["order_time"].values + pd.to_timedelta(rng.uniform(2, 240, nr), unit="h"),
    "audit_status": rng.choice(["审核通过", "审核中", "已驳回"], size=nr, p=[0.91, 0.06, 0.03]),
    "is_fast_refund": rng.random(nr) < 0.22,
})
refunds.to_parquet(os.path.join(RAW, "refunds.parquet"), index=False)

# ----------------------------------------------------------------------------
# 4. 渠道日流量
# ----------------------------------------------------------------------------
print("[5/6] 生成渠道日流量表 traffic_daily ...")
# 由真实订单反推流量，保证「订单表」与「流量表」严格一致：
#   uv = 订单数 / 转化率，pv = uv * 人均浏览页数，gmv = 当日该渠道成交额
CVR_BASE = {"APP": 0.038, "微信小程序": 0.042, "网页商城": 0.021,
            "抖音直播": 0.052, "线下门店": 0.28}
paid_orders = orders[orders["status"] == "已完成"]
agg = paid_orders.groupby(["order_date", "channel"]).agg(
    order_cnt=("order_id", "count"), gmv=("amount", "sum")).reset_index()
agg_idx = {(r.order_date, r.channel): (int(r.order_cnt), float(r.gmv)) for r in agg.itertuples()}

traffic_rows = []
for d in DAY_LIST:
    for ch in CHANNELS:
        od, gmv = agg_idx.get((d, ch), (0, 0.0))
        if od == 0:
            od, gmv = 1, round(float(np.exp(rng.normal(5.6, 0.5))), 2)  # 极端零单日的兜底
        cvr = CVR_BASE[ch] * rng.uniform(0.94, 1.06)
        uv = max(1, int(round(od / cvr)))
        cvr = od / uv
        pv = int(uv * rng.uniform(3.2, 5.8))
        new_uv = int(uv * rng.uniform(0.18, 0.42))
        traffic_rows.append((d, ch, pv, uv, new_uv, od, round(gmv, 2), round(cvr, 5)))
traffic = pd.DataFrame(traffic_rows, columns=[
    "stat_date", "channel", "pv", "uv", "new_uv", "order_cnt", "gmv", "conversion_rate"])
traffic.to_parquet(os.path.join(RAW, "traffic_daily.parquet"), index=False)

# ----------------------------------------------------------------------------
# 5. 营销活动
# ----------------------------------------------------------------------------
print("[6/6] 生成营销活动表 campaigns ...")
camp_rows = []
for i, (name, s, e, mult, level) in enumerate(campaign_defs, start=1):
    span = (e - s).days + 1
    budget = round(float(rng.uniform(60, 900) * span), 2)
    camp_rows.append((f"C{i:03d}", name, s, e, level, budget,
                      round(budget * rng.uniform(1.8, 4.6), 2), bool(mult > 2.0)))
campaigns = pd.DataFrame(camp_rows, columns=[
    "campaign_id", "campaign_name", "start_date", "end_date", "level",
    "budget", "gmv_increment", "is_super"])
campaigns.to_parquet(os.path.join(RAW, "campaigns.parquet"), index=False)

# ----------------------------------------------------------------------------
# 6. 汇总
# ----------------------------------------------------------------------------
paid = orders[orders.status == "已完成"]
summary = {
    "seed": SEED,
    "date_range": [str(START), str(END)],
    "rows": {
        "users": int(len(users)),
        "products": int(len(products)),
        "orders": int(len(orders)),
        "refunds": int(len(refunds)),
        "traffic_daily": int(len(traffic)),
        "campaigns": int(len(campaigns)),
    },
    "total_rows": int(len(users) + len(products) + len(orders) + len(refunds) + len(traffic) + len(campaigns)),
    "gmv_paid": round(float(paid["amount"].sum()), 2),
    "orders_paid": int(len(paid)),
    "buyers": int(paid.user_id.nunique()),
}
with open(os.path.join(BASE, "dataset_summary.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)

print("\n===== 数据集构建完成 =====")
print(json.dumps(summary, ensure_ascii=False, indent=2))
