#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
电商真实毛利与推广费 ROI 算账工具 v1.0
=====================================================================
把订单实付、商品成本、快递费、平台扣点、推广费（直通车 / 千川 / 多多推广）、仅退款与退货损失合并，
按 SKU 算出：真实毛利、真实毛利率、亏损 SKU 预警、推广费 ROI 与盈亏平衡 ROI。

适用：抖店、拼多多、淘宝/天猫等店铺导出的 CSV（UTF-8、UTF-8-SIG 或 GBK 编码均可）。
只读取你的导出文件，不会修改原文件；结果写到「毛利结果」文件夹，全部可用 Excel 直接打开。

用法：
    python 毛利算账工具.py                # 读取脚本所在文件夹下的 6 个 CSV
    python 毛利算账工具.py 我的数据目录    # 指定数据目录
    python 毛利算账工具.py 我的数据目录 输出目录

需要的文件（文件名固定，列名可在下方「列名映射」里改）：
    订单明细.csv  商品成本表.csv  发货快递费.csv  平台扣费.csv  推广费用.csv  售后记录.csv

只依赖 Python 3.8+ 自带库，不需要安装任何第三方包。
"""
import csv
import io
import json
import sys
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

VERSION = "1.0"

# ---------------- 列名映射：如果你的导出列名不同，只改这里右边的名字 ----------------
COL = {
    "订单明细": {"订单号": "订单号", "平台": "平台", "SKU编码": "SKU编码", "商品名称": "商品名称",
              "数量": "数量", "买家实付": "买家实付", "订单状态": "订单状态"},
    "商品成本表": {"SKU编码": "SKU编码", "商品名称": "商品名称", "单位成本": "单位成本"},
    "发货快递费": {"订单号": "订单号", "快递费": "快递费"},
    "平台扣费": {"订单号": "订单号", "平台服务费": "平台服务费"},
    "推广费用": {"推广渠道": "推广渠道", "SKU编码": "SKU编码", "推广花费": "推广花费"},
    "售后记录": {"订单号": "订单号", "售后类型": "售后类型", "退款金额": "退款金额",
              "商品是否退回": "商品是否退回", "售后状态": "售后状态"},
}
FILES = {k: k + ".csv" for k in COL}
OPTIONAL = {"售后记录"}   # 没有售后时可以不提供

# ---------------- 规则参数 ----------------
CANCELLED_WORDS = ("已关闭", "已取消", "交易关闭", "取消", "待付款", "等待买家付款")
REFUND_DONE_WORDS = ("成功", "完成")      # 售后状态包含这些字才计入退款；为空也计入
RETURNED_YES = ("是", "已退回", "已收到退货", "Y", "y", "yes")
LOW_MARGIN_RATE = Decimal("0.10")        # 真实毛利率低于 10% 标记为「低毛利」
FULL_REFUND_WORDS = ("仅退款", "退货退款", "退款")


def D(x):
    x = str(x if x is not None else "").replace(",", "").replace("¥", "").replace("￥", "").strip()
    if x in ("", "-"):
        return Decimal("0")
    try:
        return Decimal(x)
    except Exception:
        return Decimal("0")


def q2(x):
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def read_csv(path: Path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "gbk", "utf-8"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit(f"无法识别文件编码：{path}")
    rows = list(csv.DictReader(io.StringIO(text)))
    return [{(k or "").strip().lstrip("\ufeff"): (v or "").strip().lstrip("\t'").strip() for k, v in r.items()} for r in rows]


def pct(x):
    return "—" if x is None else f"{(x * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}%"


def num(x, nd=2):
    if x is None:
        return "—"
    return str(Decimal(x).quantize(Decimal("0.01") if nd == 2 else Decimal("0.0001"), rounding=ROUND_HALF_UP))


def main():
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / "毛利结果"
    data = {}
    for key, fn in FILES.items():
        p = base / fn
        if not p.exists():
            if key in OPTIONAL:
                data[key] = []
                continue
            raise SystemExit(f"找不到文件：{p}\n请把数据文件放在同一文件夹，文件名保持为：{', '.join(FILES.values())}")
        rows = read_csv(p)
        missing = [c for c in COL[key].values() if rows and c not in rows[0]]
        if missing:
            raise SystemExit(f"{fn} 缺少列：{', '.join(missing)}。请检查表头，或修改脚本顶部「列名映射」。")
        data[key] = rows

    C = COL
    notes = []   # 数据提示

    # 成本表
    cost = {}
    names = {}
    for r in data["商品成本表"]:
        sku = r[C["商品成本表"]["SKU编码"]]
        cost[sku] = D(r[C["商品成本表"]["单位成本"]])
        names[sku] = r[C["商品成本表"]["商品名称"]]

    # 订单（去重）
    orders = {}
    dup = 0
    raw_rows = len(data["订单明细"])
    for r in data["订单明细"]:
        no = r[C["订单明细"]["订单号"]]
        if no in orders:
            dup += 1
            continue
        orders[no] = r
    if dup:
        notes.append(f"订单明细有 {dup} 行重复订单号，已去重")

    ship = defaultdict(lambda: Decimal("0"))
    shipped = set()
    for r in data["发货快递费"]:
        no = r[C["发货快递费"]["订单号"]]
        ship[no] += D(r[C["发货快递费"]["快递费"]])
        shipped.add(no)
        if no not in orders:
            notes.append(f"发货快递费中的订单 {no} 不在订单明细中，未计入")

    pfee = defaultdict(lambda: Decimal("0"))
    for r in data["平台扣费"]:
        no = r[C["平台扣费"]["订单号"]]
        pfee[no] += D(r[C["平台扣费"]["平台服务费"]])
        if no not in orders:
            notes.append(f"平台扣费中的订单 {no} 不在订单明细中，未计入")

    afters = defaultdict(list)
    for r in data["售后记录"]:
        st = r[C["售后记录"]["售后状态"]]
        if st and not any(w in st for w in REFUND_DONE_WORDS):
            continue
        afters[r[C["售后记录"]["订单号"]]].append(r)

    promo = defaultdict(lambda: Decimal("0"))
    promo_ch = defaultdict(lambda: defaultdict(lambda: Decimal("0")))
    for r in data["推广费用"]:
        sku = r[C["推广费用"]["SKU编码"]]
        amt = D(r[C["推广费用"]["推广花费"]])
        promo[sku] += amt
        promo_ch[sku][r[C["推广费用"]["推广渠道"]] or "未标注渠道"] += amt

    S = defaultdict(lambda: defaultdict(lambda: Decimal("0")))
    N = defaultdict(lambda: defaultdict(int))
    detail = []
    excluded = 0
    missing_cost = set()

    for no, r in orders.items():
        sku = r[C["订单明细"]["SKU编码"]]
        status = r[C["订单明细"]["订单状态"]]
        paid = D(r[C["订单明细"]["买家实付"]])
        qty = int(D(r[C["订单明细"]["数量"]]) or 1)
        af = afters.get(no, [])
        refund = sum((D(a[C["售后记录"]["退款金额"]]) for a in af), Decimal("0"))
        refund = min(refund, paid)
        is_ship = no in shipped
        cancelled = any(w in status for w in CANCELLED_WORDS)
        if cancelled and not is_ship:
            excluded += 1
            continue   # 未付款关闭 / 未发货即退款：没有收入，也没有成本
        if sku not in cost:
            missing_cost.add(sku)
        unit = cost.get(sku, Decimal("0"))
        names.setdefault(sku, r[C["订单明细"]["商品名称"]])

        full_refund = refund >= paid and paid > 0
        returned = any((a[C["售后记录"]["商品是否退回"]] in RETURNED_YES) for a in af)
        # 商品成本：已发货才产生；全额退款且商品已退回，视为成本收回
        cogs = unit * qty if is_ship else Decimal("0")
        if is_ship and full_refund and returned:
            cogs = Decimal("0")
        freight = ship[no] if is_ship else Decimal("0")
        fee = pfee[no]
        net = paid - refund
        profit_before_promo = net - cogs - freight - fee

        s = S[sku]
        N[sku]["订单数"] += 1
        N[sku]["销量"] += qty if is_ship else 0
        s["买家实付"] += paid
        s["退款金额"] += refund
        s["净收入"] += net
        s["商品成本"] += cogs
        s["快递费"] += freight
        s["平台扣费"] += fee
        s["推广前毛利"] += profit_before_promo
        loss_type = ""
        if refund > 0:
            N[sku]["退款订单数"] += 1
            if full_refund and is_ship and not returned:
                # 仅退款（或退货退款但货未退回）：退了钱，货和快递费都损失
                s["仅退款损失"] += refund + cogs + freight
                loss_type = "仅退款/货未退回"
                N[sku]["仅退款损失单数"] += 1
            elif full_refund and is_ship and returned:
                s["退货损失"] += freight + fee
                loss_type = "退货退款（货已退回）"
                N[sku]["退货退款单数"] += 1
            elif not full_refund:
                loss_type = "部分退款"
                N[sku]["部分退款单数"] += 1
        detail.append({
            "订单号": no, "平台": r[C["订单明细"].get("平台", "平台")] if "平台" in r else "",
            "SKU编码": sku, "商品名称": names.get(sku, ""), "数量": qty, "是否发货": "是" if is_ship else "否",
            "买家实付": q2(paid), "退款金额": q2(refund), "净收入": q2(net), "商品成本": q2(cogs),
            "快递费": q2(freight), "平台扣费": q2(fee), "推广前毛利": q2(profit_before_promo),
            "售后情况": loss_type,
        })

    if missing_cost:
        notes.append("以下 SKU 在商品成本表中没有成本，按 0 计算：" + "、".join(sorted(missing_cost)))
    for sku in promo:
        S[sku]  # 有推广费但没有订单的 SKU 也列出

    rows = []
    for sku in sorted(S):
        s = S[sku]
        pr = promo.get(sku, Decimal("0"))
        net = s["净收入"]
        before = s["推广前毛利"]
        real = before - pr
        margin_before = (before / net) if net > 0 else None
        margin_real = (real / net) if net > 0 else None
        roi = (net / pr) if pr > 0 else None
        if pr > 0 and before > 0:
            be_roi = net / before
            be_sales = pr * net / before       # 推广费不变时，达到盈亏平衡所需净收入
            max_promo = before                # 保持盈亏平衡可承受的最大推广费
        else:
            be_roi = be_sales = None
            max_promo = before if before > 0 else Decimal("0")
        if real < 0:
            flag = "亏损"
        elif margin_real is not None and margin_real < LOW_MARGIN_RATE:
            flag = "低毛利"
        else:
            flag = "盈利"
        if pr > 0 and roi is not None and be_roi is not None:
            roi_state = "推广后盈利" if roi >= be_roi else "推广后亏损"
        elif pr > 0:
            roi_state = "推广前已亏损"
        else:
            roi_state = "无推广费"
        rows.append(dict(sku=sku, name=names.get(sku, ""), n=N[sku], s=s, promo=pr, net=net, before=before,
                         real=real, mb=margin_before, mr=margin_real, roi=roi, be_roi=be_roi,
                         be_sales=be_sales, max_promo=max_promo, flag=flag, roi_state=roi_state,
                         ch=promo_ch.get(sku, {})))

    T = defaultdict(lambda: Decimal("0"))
    for x in rows:
        for k in ("买家实付", "退款金额", "净收入", "商品成本", "快递费", "平台扣费", "仅退款损失", "退货损失"):
            T[k] += x["s"][k]
        T["推广前毛利"] += x["before"]; T["推广费"] += x["promo"]; T["真实毛利"] += x["real"]
    total_orders = sum(x["n"]["订单数"] for x in rows)

    out.mkdir(parents=True, exist_ok=True)

    def wcsv(name, header, body):
        with open(out / name, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f); w.writerow(header); [w.writerow(b) for b in body]

    wcsv("SKU毛利表.csv",
         ["SKU编码", "商品名称", "订单数", "发货销量", "买家实付", "退款金额", "净收入", "商品成本", "快递费",
          "平台扣费", "推广前毛利", "推广前毛利率", "推广费", "真实毛利", "真实毛利率", "状态", "仅退款损失", "退货损失"],
         [[x["sku"], x["name"], x["n"]["订单数"], x["n"]["销量"], num(x["s"]["买家实付"]), num(x["s"]["退款金额"]),
           num(x["net"]), num(x["s"]["商品成本"]), num(x["s"]["快递费"]), num(x["s"]["平台扣费"]), num(x["before"]),
           pct(x["mb"]), num(x["promo"]), num(x["real"]), pct(x["mr"]), x["flag"], num(x["s"]["仅退款损失"]),
           num(x["s"]["退货损失"])] for x in rows]
         + [["合计", "", total_orders, sum(x["n"]["销量"] for x in rows), num(T["买家实付"]), num(T["退款金额"]),
             num(T["净收入"]), num(T["商品成本"]), num(T["快递费"]), num(T["平台扣费"]), num(T["推广前毛利"]),
             pct(T["推广前毛利"] / T["净收入"] if T["净收入"] else None), num(T["推广费"]), num(T["真实毛利"]),
             pct(T["真实毛利"] / T["净收入"] if T["净收入"] else None), "",
             num(T["仅退款损失"]), num(T["退货损失"])]])

    warn = sorted([x for x in rows if x["flag"] != "盈利"], key=lambda x: x["real"])
    def reason(x):
        rs = []
        if x["before"] < 0:
            rs.append("不投推广也亏损（成本、快递、扣费、退款超过净收入）")
        elif x["promo"] > x["before"]:
            rs.append("推广费超过推广前毛利")
        if x["s"]["仅退款损失"] > 0:
            rs.append(f"仅退款/货未退回 {x['n']['仅退款损失单数']} 单，损失 {num(x['s']['仅退款损失'])} 元")
        if x["flag"] == "低毛利" and not rs:
            rs.append("真实毛利率低于 10%")
        return "；".join(rs) or "真实毛利率偏低"
    wcsv("亏损SKU预警清单.csv",
         ["SKU编码", "商品名称", "状态", "净收入", "推广前毛利", "推广费", "真实毛利", "真实毛利率", "原因", "建议"],
         [[x["sku"], x["name"], x["flag"], num(x["net"]), num(x["before"]), num(x["promo"]), num(x["real"]),
           pct(x["mr"]), reason(x),
           ("先核对成本、售价和仅退款；推广费降到 " + num(x["max_promo"]) + " 元以内才不亏" if x["real"] < 0 and x["before"] > 0
            else "先解决售价低于成本或退款损失，再考虑推广" if x["real"] < 0
            else "关注推广费和退款，避免转为亏损")] for x in warn])

    wcsv("推广ROI盈亏平衡表.csv",
         ["SKU编码", "商品名称", "推广渠道", "推广费", "净收入", "推广前毛利率", "实际ROI(净收入/推广费)",
          "盈亏平衡ROI", "盈亏平衡所需净收入", "可承受最大推广费", "推广后毛利", "判断"],
         [[x["sku"], x["name"], "、".join(f"{k} {num(v)}" for k, v in sorted(x["ch"].items())), num(x["promo"]),
           num(x["net"]), pct(x["mb"]), num(x["roi"]), num(x["be_roi"]), num(x["be_sales"]), num(x["max_promo"]),
           num(x["real"]), x["roi_state"]] for x in sorted(rows, key=lambda x: (x["roi"] / x["be_roi"]) if (x["roi"] and x["be_roi"]) else Decimal("999"))])

    wcsv("订单毛利明细.csv",
         ["订单号", "平台", "SKU编码", "商品名称", "数量", "是否发货", "买家实付", "退款金额", "净收入", "商品成本",
          "快递费", "平台扣费", "推广前毛利", "售后情况"],
         [["\t" + d["订单号"]] + [d[k] for k in ("平台", "SKU编码", "商品名称", "数量", "是否发货", "买家实付", "退款金额",
                                          "净收入", "商品成本", "快递费", "平台扣费", "推广前毛利", "售后情况")] for d in detail])

    summary = {
        "工具版本": VERSION,
        "订单明细行数": raw_rows,
        "去重后订单数": len(orders),
        "剔除的未成交订单数（未付款关闭/未发货退款）": excluded,
        "计入计算的订单数": total_orders,
        "SKU数": len(rows),
        "买家实付合计": float(q2(T["买家实付"])),
        "退款合计": float(q2(T["退款金额"])),
        "净收入合计": float(q2(T["净收入"])),
        "商品成本合计": float(q2(T["商品成本"])),
        "快递费合计": float(q2(T["快递费"])),
        "平台扣费合计": float(q2(T["平台扣费"])),
        "推广前毛利合计": float(q2(T["推广前毛利"])),
        "推广费合计": float(q2(T["推广费"])),
        "真实毛利合计": float(q2(T["真实毛利"])),
        "真实毛利率（合计）": pct(T["真实毛利"] / T["净收入"] if T["净收入"] else None),
        "仅退款损失合计": float(q2(T["仅退款损失"])),
        "退货损失合计": float(q2(T["退货损失"])),
        "亏损SKU数": sum(1 for x in rows if x["flag"] == "亏损"),
        "低毛利SKU数": sum(1 for x in rows if x["flag"] == "低毛利"),
        "SKU明细": {x["sku"]: {"商品名称": x["name"], "订单数": x["n"]["订单数"], "净收入": float(q2(x["net"])),
                          "推广前毛利": float(q2(x["before"])), "推广前毛利率": pct(x["mb"]),
                          "推广费": float(q2(x["promo"])), "真实毛利": float(q2(x["real"])),
                          "真实毛利率": pct(x["mr"]), "实际ROI": num(x["roi"]), "盈亏平衡ROI": num(x["be_roi"]),
                          "状态": x["flag"], "推广判断": x["roi_state"]} for x in rows},
        "数据提示": notes,
    }
    (out / "毛利汇总.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    L = ["# 电商真实毛利与推广费 ROI 算账报告", "", f"工具版本 {VERSION}。金额单位：元。", "", "## 总览", ""]
    for k, v in summary.items():
        if isinstance(v, (dict, list)):
            continue
        L.append(f"- {k}：{v:.2f}" if isinstance(v, float) else f"- {k}：{v}")
    L += ["", "## 各 SKU 真实毛利", "",
          "| SKU | 商品 | 订单数 | 净收入 | 推广前毛利 | 推广费 | 真实毛利 | 真实毛利率 | 实际ROI | 盈亏平衡ROI | 状态 |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for x in rows:
        L.append(f"| {x['sku']} | {x['name']} | {x['n']['订单数']} | {num(x['net'])} | {num(x['before'])} | {num(x['promo'])} | "
                 f"{num(x['real'])} | {pct(x['mr'])} | {num(x['roi'])} | {num(x['be_roi'])} | {x['flag']} |")
    L += ["", "## 亏损 / 低毛利 SKU 预警", ""]
    for x in warn:
        L.append(f"- {x['sku']} {x['name']}：{x['flag']}，真实毛利 {num(x['real'])} 元。{reason(x)}")
    if not warn:
        L.append("- 没有亏损或低毛利 SKU")
    if notes:
        L += ["", "## 数据提示", ""] + [f"- {n}" for n in notes]
    L += ["", "结果只是算账提示，最终以平台后台、财务账和实际到账为准。"]
    (out / "毛利报告.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"算账完成：计入 {total_orders} 单，净收入 {q2(T['净收入'])} 元，推广费 {q2(T['推广费'])} 元，"
          f"真实毛利 {q2(T['真实毛利'])} 元（{summary['真实毛利率（合计）']}）")
    print(f"  亏损 SKU {summary['亏损SKU数']} 个，低毛利 SKU {summary['低毛利SKU数']} 个；"
          f"仅退款损失 {q2(T['仅退款损失'])} 元，退货损失 {q2(T['退货损失'])} 元")
    for x in rows:
        print(f"  - {x['sku']} {x['name']}：真实毛利 {q2(x['real'])}，真实毛利率 {pct(x['mr'])}，{x['flag']}")
    for n in notes:
        print("  提示：" + n)
    print(f"结果已保存到：{out}")


if __name__ == "__main__":
    main()
