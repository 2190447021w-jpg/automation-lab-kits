#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成《电商真实毛利与推广费 ROI 算账工具包》的合成演示数据。
【全部为虚构演示数据】店铺、SKU、订单号、金额均为程序随机生成，仅用于演示算账方法，不代表任何真实店铺。
输出：示例数据/订单明细.csv、商品成本表.csv、发货快递费.csv、平台扣费.csv、推广费用.csv、售后记录.csv"""
import csv, random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(20261222)
OUT = Path(__file__).resolve().parent / "示例数据"
OUT.mkdir(parents=True, exist_ok=True)
TAG = "虚构演示数据"

# SKU编码, 商品名称, 售价, 单位成本, 每单快递费
SKUS = [
    ("JJ-001", "加厚收纳箱 大号", 39.90, 16.50, 4.20),
    ("JJ-002", "北欧台灯 暖光", 69.00, 31.00, 6.50),
    ("JJ-003", "亚麻抱枕套", 25.50, 9.80, 3.60),
    ("JJ-004", "厨房置物架 双层", 58.00, 27.50, 6.00),
    ("JJ-005", "保温杯 500ml", 45.00, 19.00, 4.50),
    ("JJ-006", "桌面理线器", 12.90, 3.20, 3.20),
    ("JJ-007", "折叠晾衣架", 33.00, 14.50, 5.00),
    ("JJ-008", "记忆棉坐垫", 49.90, 26.00, 5.20),
]
PLATFORM_RATE = {"抖店": 0.05, "拼多多": 0.006, "淘宝": 0.05}

def w(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f); wr.writerow(header + ["数据说明"]); [wr.writerow(list(r) + [TAG]) for r in rows]

orders = []
start = datetime(2026, 12, 1, 8, 0)
base_no = 6912345678000020000
for i in range(240):
    t = start + timedelta(minutes=random.randint(0, 30 * 24 * 60 - 60))
    sku = random.choice(SKUS)
    qty = random.choice([1, 1, 1, 2, 2, 3])
    platform = random.choice(["抖店", "抖店", "拼多多", "淘宝"])
    goods = round(sku[2] * qty, 2)
    disc = random.choice([0.0, 0.0, 0.0, 2.0, 3.0, 5.0])
    paid = round(goods - disc, 2)
    orders.append(dict(no=str(base_no + i * 7 + random.randint(0, 5)), t=t, sku=sku, qty=qty, platform=platform,
                       paid=paid, status="已完成", ship=True, after=None))
orders.sort(key=lambda o: o["t"])
for i, o in enumerate(orders):
    o["no"] = str(base_no + i * 7 + random.randint(0, 5))

closed = random.sample(orders, 8)
for o in closed:
    o["status"] = "已关闭"; o["ship"] = False
active = [o for o in orders if o["status"] != "已关闭"]

# 售后：仅退款（已发货，货未退回）5 单；退货退款 6 单（其中 1 单货未退回）；部分退款 5 单；未发货仅退款 2 单
pool = list(active)
pick = random.sample(pool, 18)
for o in pick[:5]:
    o["after"] = ("仅退款", o["paid"], "否")
for o in pick[5:10]:
    o["after"] = ("退货退款", o["paid"], "是")
pick[10]["after"] = ("退货退款", pick[10]["paid"], "否")
for o in pick[11:16]:
    o["after"] = ("部分退款", round(o["paid"] * random.choice([0.2, 0.3, 0.5]), 2), "否")
for o in pick[16:18]:
    o["after"] = ("仅退款", o["paid"], "否"); o["ship"] = False; o["status"] = "已关闭"

w("订单明细.csv", ["订单号", "下单时间", "平台", "SKU编码", "商品名称", "数量", "买家实付", "订单状态"],
  [(o["no"], o["t"].strftime("%Y-%m-%d %H:%M:%S"), o["platform"], o["sku"][0], o["sku"][1], o["qty"], f'{o["paid"]:.2f}', o["status"]) for o in orders]
  + [(orders[20]["no"], orders[20]["t"].strftime("%Y-%m-%d %H:%M:%S"), orders[20]["platform"], orders[20]["sku"][0], orders[20]["sku"][1], orders[20]["qty"], f'{orders[20]["paid"]:.2f}', orders[20]["status"])])  # 1 条重复导出

w("商品成本表.csv", ["SKU编码", "商品名称", "单位成本"], [(s[0], s[1], f"{s[3]:.2f}") for s in SKUS])

ship_rows = []
for o in orders:
    if o["ship"]:
        fee = round(o["sku"][4] + (0.8 * (o["qty"] - 1)), 2)
        ship_rows.append((o["no"], (o["t"] + timedelta(hours=random.randint(6, 40))).strftime("%Y-%m-%d %H:%M:%S"), f"{fee:.2f}"))
w("发货快递费.csv", ["订单号", "发货时间", "快递费"], ship_rows)

fee_rows = []
for o in orders:
    if o["status"] == "已关闭" and not o["after"]:
        continue
    if o["after"] and o["after"][0] in ("仅退款", "退货退款") and not o["ship"]:
        continue
    rate = PLATFORM_RATE[o["platform"]]
    base = o["paid"]
    if o["after"] and o["after"][0] in ("仅退款", "退货退款"):
        base = 0.0  # 全额退款订单平台服务费退回
    elif o["after"] and o["after"][0] == "部分退款":
        base = o["paid"] - o["after"][1]
    fee_rows.append((o["no"], o["platform"], f"{round(base * rate, 2):.2f}"))
w("平台扣费.csv", ["订单号", "平台", "平台服务费"], fee_rows)

# 推广费用：按 SKU、渠道、日期
promo_plan = {  # SKU: [(渠道, 月花费)]
    "JJ-001": [("千川", 620.0), ("多多推广", 210.0)],
    "JJ-002": [("千川", 1450.0), ("直通车", 380.0)],
    "JJ-003": [("多多推广", 260.0)],
    "JJ-004": [("千川", 540.0), ("直通车", 300.0)],
    "JJ-005": [("直通车", 420.0), ("多多推广", 150.0)],
    "JJ-006": [("多多推广", 480.0), ("千川", 350.0)],
    "JJ-007": [("直通车", 180.0)],
    "JJ-008": [("千川", 760.0)],
}
prow = []
for sku, plans in promo_plan.items():
    for ch, total in plans:
        days = sorted(random.sample(range(1, 31), 10))
        weights = [random.uniform(0.6, 1.4) for _ in days]
        sw = sum(weights)
        parts = [round(total * x / sw, 2) for x in weights]
        parts[-1] = round(total - sum(parts[:-1]), 2)
        for d, p in zip(days, parts):
            prow.append((f"2026-12-{d:02d}", ch, sku, f"{p:.2f}"))
prow.sort()
w("推广费用.csv", ["日期", "推广渠道", "SKU编码", "推广花费"], prow)

after_rows = []
for o in orders:
    if o["after"]:
        typ, amt, back = o["after"]
        after_rows.append((o["no"], typ, f"{amt:.2f}", back, "退款成功", (o["t"] + timedelta(days=random.randint(2, 9))).strftime("%Y-%m-%d %H:%M:%S")))
w("售后记录.csv", ["订单号", "售后类型", "退款金额", "商品是否退回", "售后状态", "退款时间"], after_rows)
print("示例数据已生成（全部为虚构演示数据）：", OUT)
