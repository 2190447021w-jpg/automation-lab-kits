#!/usr/bin/env python3
"""生成第 1 期的合成演示数据（全部为虚构数据，仅用于演示对账方法）。
输出：示例数据/订单明细.csv、发货记录.csv、售后记录.csv、资金账单.csv"""
import csv, random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(20261201)
OUT = Path(__file__).resolve().parent / "示例数据"
OUT.mkdir(parents=True, exist_ok=True)

products = [("加厚收纳箱 大号", 39.9), ("北欧台灯 暖光", 69.0), ("亚麻抱枕套", 25.5),
            ("厨房置物架 双层", 58.0), ("保温杯 500ml", 45.0), ("桌面理线器", 12.9),
            ("折叠晾衣架", 33.0), ("记忆棉坐垫", 49.9)]
statuses_cancel = "已关闭"

orders = []
start = datetime(2026, 12, 1, 8, 0)
base_no = 6912345678000010000
for i in range(180):
    t = start + timedelta(minutes=random.randint(0, 30 * 24 * 60 - 60))
    name, price = random.choice(products)
    qty = random.choice([1, 1, 1, 2, 2, 3])
    goods = round(price * qty, 2)
    freight = random.choice([0.0, 0.0, 0.0, 6.0])
    paid = round(goods + freight, 2)
    orders.append(dict(no=str(base_no + i * 7 + random.randint(0, 5)), t=t, name=name, price=price,
                       qty=qty, goods=goods, freight=freight, paid=paid, status="已完成",
                       refund=None, ship=True))
orders.sort(key=lambda o: o["t"])

live = [o for o in orders]
# 已关闭（未付款取消）：不发货、不结算
for o in random.sample(live, 6):
    o["status"] = statuses_cancel; o["ship"] = False
active = [o for o in live if o["status"] != statuses_cancel]

# 全额退款但已发货（退货退款 3 单，仅退款未退货 2 单）
pool = [o for o in active]
full_ref = random.sample(pool, 5)
for k, o in enumerate(full_ref):
    o["refund"] = ("退货退款" if k < 3 else "仅退款", o["paid"])
    o["status"] = "已关闭"
# 部分退款
part_pool = [o for o in active if o not in full_ref]
for o in random.sample(part_pool, 4):
    o["refund"] = ("部分退款", round(o["paid"] * random.choice([0.2, 0.3, 0.5]), 2))
# 已付款未发货（漏发）
ns_pool = [o for o in active if not o["refund"]]
not_shipped = random.sample(ns_pool, 3)
for o in not_shipped:
    o["ship"] = False; o["status"] = "待发货"

def fmt(t): return t.strftime("%Y-%m-%d %H:%M:%S")

# 订单明细（含 2 条重复导出行）
rows = []
for o in orders:
    rows.append([o["no"], fmt(o["t"]), o["name"], o["qty"], f'{o["goods"]:.2f}', f'{o["freight"]:.2f}',
                 f'{o["paid"]:.2f}', o["status"]])
dup_src = random.sample([o for o in active if o["ship"] and not o["refund"]], 2)
for o in dup_src:
    rows.append([o["no"], fmt(o["t"]), o["name"], o["qty"], f'{o["goods"]:.2f}', f'{o["freight"]:.2f}',
                 f'{o["paid"]:.2f}', o["status"]])
rows.sort(key=lambda r: r[1])
with open(OUT / "订单明细.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["订单号", "下单时间", "商品名称", "数量", "商品金额", "运费", "买家实付", "订单状态"]); w.writerows(rows)

# 发货记录（含 1 条重复发货行、1 条找不到订单的发货）
srows = []
for o in orders:
    if o["ship"]:
        srows.append([o["no"], fmt(o["t"] + timedelta(hours=random.randint(6, 40))), "SF" + str(random.randint(10**11, 10**12 - 1)), o["qty"]])
dup_ship = random.choice([o for o in active if o["ship"] and not o["refund"] and o not in dup_src])
s = [r for r in srows if r[0] == dup_ship["no"]][0]
srows.append(list(s))
ghost = str(base_no + 99991)
srows.append([ghost, "2026-12-30 18:20:00", "SF" + str(random.randint(10**11, 10**12 - 1)), 1])
srows.sort(key=lambda r: r[1])
with open(OUT / "发货记录.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["订单号", "发货时间", "运单号", "发货数量"]); w.writerows(srows)

# 售后记录
arows = []
for o in orders:
    if o["refund"]:
        typ, amt = o["refund"]
        arows.append([o["no"], typ, f"{amt:.2f}", fmt(o["t"] + timedelta(days=random.randint(2, 8))), "退款成功"])
arows.sort(key=lambda r: r[3])
with open(OUT / "售后记录.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["订单号", "售后类型", "退款金额", "退款时间", "售后状态"]); w.writerows(arows)

# 资金账单：货款结算入账 + 退款扣回 + 平台费用
brows = []
missing_settle = random.sample([o for o in active if o["ship"] and not o["refund"]], 2)
fee_mismatch = random.sample([o for o in active if o["ship"] and not o["refund"] and o not in missing_settle], 3)
for o in orders:
    if o["status"] == statuses_cancel and not o["refund"]:
        continue
    if o in not_shipped:
        continue  # 未发货不结算
    if o in missing_settle:
        continue
    st = o["t"] + timedelta(days=random.randint(8, 14))
    if st.month != 12:
        st = datetime(2026, 12, 31, 10, 0)
    fee = round(o["paid"] * 0.05, 2)
    comm = round(o["goods"] * 0.01, 2)
    if o in fee_mismatch:
        fee = round(fee + random.choice([1.5, 2.0, 3.2]), 2)
    net = round(o["paid"] - fee - comm, 2)
    brows.append([fmt(st), o["no"], "货款结算入账", "入账", f"{net:.2f}", f"{o['paid']:.2f}", f"{fee:.2f}", f"{comm:.2f}", ""])
    if o["refund"]:
        typ, amt = o["refund"]
        rt = o["t"] + timedelta(days=random.randint(9, 16))
        if rt.month != 12: rt = datetime(2026, 12, 31, 15, 0)
        brows.append([fmt(rt), o["no"], "退款-结算后退款-退用户", "出账", f"{amt:.2f}", "0.00", "0.00", "0.00", typ])
brows.append(["2026-12-15 09:00:00", "", "提现", "出账", "3000.00", "0.00", "0.00", "0.00", "提现到银行卡"])
brows.sort(key=lambda r: r[0])
with open(OUT / "资金账单.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["动账时间", "订单号", "动账场景", "动账方向", "动账金额", "订单实付应结", "平台服务费", "佣金", "备注"]); w.writerows(brows)

print("orders", len(orders), "rows", len(rows), "ship", len(srows), "after", len(arows), "bill", len(brows))
