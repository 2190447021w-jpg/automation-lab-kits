#!/usr/bin/env python3
"""独立校验：不用工具代码，按定义用「分」为单位的整数重新计算，与工具输出逐项比对。
用法：python3 独立校验.py kit/示例数据 kit/示例结果"""
import csv, json, sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
D = Path(sys.argv[1]); R = Path(sys.argv[2])
def rd(n): return list(csv.DictReader(open(D / n, encoding="utf-8-sig")))
def c(x): return int((Decimal(x) * 100).to_integral_value(ROUND_HALF_UP))
orders = {}
for r in rd("订单明细.csv"): orders.setdefault(r["订单号"], r)
cost = {r["SKU编码"]: c(r["单位成本"]) for r in rd("商品成本表.csv")}
ship = {}
for r in rd("发货快递费.csv"): ship[r["订单号"]] = ship.get(r["订单号"], 0) + c(r["快递费"])
fee = {}
for r in rd("平台扣费.csv"): fee[r["订单号"]] = fee.get(r["订单号"], 0) + c(r["平台服务费"])
aft = {}
for r in rd("售后记录.csv"):
    a = aft.setdefault(r["订单号"], {"refund": 0, "back": False})
    a["refund"] += c(r["退款金额"]); a["back"] |= r["商品是否退回"] == "是"
promo = {}
for r in rd("推广费用.csv"): promo[r["SKU编码"]] = promo.get(r["SKU编码"], 0) + c(r["推广花费"])
S = {}
for no, o in orders.items():
    if o["订单状态"] == "已关闭" and no not in ship: continue
    sku = o["SKU编码"]; s = S.setdefault(sku, dict(paid=0, refund=0, net=0, cogs=0, fr=0, fee=0, before=0, lonly=0, lret=0, n=0))
    paid = c(o["买家实付"]); ref = min(aft.get(no, {}).get("refund", 0), paid); back = aft.get(no, {}).get("back", False)
    shipped = no in ship
    cogs = cost[sku] * int(o["数量"]) if shipped else 0
    if shipped and ref >= paid and back: cogs = 0
    fr = ship.get(no, 0) if shipped else 0; fe = fee.get(no, 0)
    s["n"] += 1; s["paid"] += paid; s["refund"] += ref; s["net"] += paid - ref; s["cogs"] += cogs; s["fr"] += fr; s["fee"] += fe
    s["before"] += paid - ref - cogs - fr - fe
    if ref >= paid and paid > 0 and shipped:
        if not back: s["lonly"] += ref + cogs + fr
        else: s["lret"] += fr + fe
errs = []; checks = 0
def chk(label, a, b):
    global checks
    checks += 1
    if a != b: errs.append(f"{label}: 独立计算 {a} ≠ 工具 {b}")
tool = {r["SKU编码"]: r for r in csv.DictReader(open(R / "SKU毛利表.csv", encoding="utf-8-sig"))}
for sku, s in sorted(S.items()):
    t = tool[sku]; pr = promo.get(sku, 0); real = s["before"] - pr
    for lab, v, col in [("买家实付", s["paid"], "买家实付"), ("退款", s["refund"], "退款金额"), ("净收入", s["net"], "净收入"),
                        ("商品成本", s["cogs"], "商品成本"), ("快递费", s["fr"], "快递费"), ("平台扣费", s["fee"], "平台扣费"),
                        ("推广前毛利", s["before"], "推广前毛利"), ("推广费", pr, "推广费"), ("真实毛利", real, "真实毛利"),
                        ("仅退款损失", s["lonly"], "仅退款损失"), ("退货损失", s["lret"], "退货损失")]:
        chk(f"{sku} {lab}", v, c(t[col]))
    chk(f"{sku} 订单数", s["n"], int(t["订单数"]))
    mr = (Decimal(real) / Decimal(s["net"]) * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    chk(f"{sku} 真实毛利率", f"{mr}%", t["真实毛利率"])
    flag = "亏损" if real < 0 else ("低毛利" if mr < 10 else "盈利")
    chk(f"{sku} 状态", flag, t["状态"])
roi = {r["SKU编码"]: r for r in csv.DictReader(open(R / "推广ROI盈亏平衡表.csv", encoding="utf-8-sig"))}
for sku, s in sorted(S.items()):
    pr = promo.get(sku, 0)
    chk(f"{sku} 实际ROI", str((Decimal(s["net"]) / pr).quantize(Decimal("0.01"), ROUND_HALF_UP)), roi[sku]["实际ROI(净收入/推广费)"])
    chk(f"{sku} 盈亏平衡ROI", str((Decimal(s["net"]) / s["before"]).quantize(Decimal("0.01"), ROUND_HALF_UP)), roi[sku]["盈亏平衡ROI"])
    chk(f"{sku} 可承受最大推广费", s["before"], c(roi[sku]["可承受最大推广费"]))
tot = tool["合计"]
for lab, key, col in [("买家实付", "paid", "买家实付"), ("退款", "refund", "退款金额"), ("净收入", "net", "净收入"), ("商品成本", "cogs", "商品成本"),
                      ("快递费", "fr", "快递费"), ("平台扣费", "fee", "平台扣费"), ("推广前毛利", "before", "推广前毛利"),
                      ("仅退款损失", "lonly", "仅退款损失"), ("退货损失", "lret", "退货损失")]:
    chk("合计 " + lab, sum(s[key] for s in S.values()), c(tot[col]))
chk("合计 推广费", sum(promo.values()), c(tot["推广费"]))
chk("合计 真实毛利", sum(s["before"] for s in S.values()) - sum(promo.values()), c(tot["真实毛利"]))
chk("合计 订单数", sum(s["n"] for s in S.values()), int(tot["订单数"]))
det = list(csv.DictReader(open(R / "订单毛利明细.csv", encoding="utf-8-sig")))
chk("订单明细行数", sum(s["n"] for s in S.values()), len(det))
chk("订单明细 推广前毛利之和", sum(s["before"] for s in S.values()), sum(c(d["推广前毛利"]) for d in det))
js = json.load(open(R / "毛利汇总.json", encoding="utf-8"))
chk("JSON 真实毛利", sum(s["before"] for s in S.values()) - sum(promo.values()), c(str(js["真实毛利合计"])))
warn = list(csv.DictReader(open(R / "亏损SKU预警清单.csv", encoding="utf-8-sig")))
chk("预警清单 SKU", sorted(k for k, s in S.items() if s["before"] - promo.get(k, 0) < 0 or (Decimal(s["before"] - promo.get(k, 0)) / s["net"]) < Decimal("0.10")), sorted(w["SKU编码"] for w in warn))
print(f"独立校验：共比对 {checks} 项，", "全部一致 ✓" if not errs else "发现不一致")
for e in errs: print("  ", e)
sys.exit(1 if errs else 0)
