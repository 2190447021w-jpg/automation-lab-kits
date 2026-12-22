#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
电商店铺月底对账工具 v1.0  ——  订单 / 发货 / 售后 / 资金账单 四方核对
=====================================================================
适用：抖店、拼多多、淘宝/天猫等店铺导出的 CSV（UTF-8 或 GBK 编码均可）。
只读取你的导出文件，不会修改原文件；结果写到「对账结果」文件夹。

用法：
    python 对账工具.py                # 读取当前文件夹下的 4 个 CSV
    python 对账工具.py 我的数据目录    # 指定数据目录

需要的文件（文件名固定，列名可在下方「列名映射」里改）：
    订单明细.csv   发货记录.csv   售后记录.csv   资金账单.csv

只依赖 Python 3.8+ 自带库，不需要安装任何第三方包。
"""
import csv
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

VERSION = "1.0"

# ---------------- 列名映射：如果你的导出列名不同，只改这里 ----------------
COL = {
    "订单明细": {"订单号": "订单号", "下单时间": "下单时间", "商品名称": "商品名称", "数量": "数量",
              "买家实付": "买家实付", "订单状态": "订单状态"},
    "发货记录": {"订单号": "订单号", "发货时间": "发货时间", "运单号": "运单号"},
    "售后记录": {"订单号": "订单号", "售后类型": "售后类型", "退款金额": "退款金额", "售后状态": "售后状态"},
    "资金账单": {"订单号": "订单号", "动账时间": "动账时间", "动账场景": "动账场景", "动账方向": "动账方向",
              "动账金额": "动账金额", "订单实付应结": "订单实付应结", "平台服务费": "平台服务费", "佣金": "佣金"},
}
FILES = {"订单明细": "订单明细.csv", "发货记录": "发货记录.csv", "售后记录": "售后记录.csv", "资金账单": "资金账单.csv"}

# ---------------- 规则参数 ----------------
CANCELLED_WORDS = ("已关闭", "已取消", "交易关闭", "取消")   # 视为未成交的订单状态
UNPAID_WORDS = ("待付款", "等待买家付款")
REFUND_DONE_WORDS = ("成功", "完成", "")                    # 售后状态包含这些字才计入退款
PLATFORM_FEE_RATE = 0.05     # 平台服务费约定费率（按订单实付），请按你店铺的实际费率修改
COMMISSION_RATE = 0.01       # 佣金约定费率（按订单实付），没有佣金就填 0
FEE_TOLERANCE = 0.05         # 费用允许的四舍五入误差（元）
SETTLE_SCENE_WORD = "货款结算"  # 资金账单中代表货款结算入账的「动账场景」关键词
REFUND_SCENE_WORD = "退款"      # 资金账单中代表退款扣回的「动账场景」关键词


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
    return [{(k or "").strip(): (v or "").strip().lstrip("\t'").strip() for k, v in r.items()} for r in rows]


def money(x):
    x = (x or "0").replace(",", "").replace("¥", "").replace("￥", "").strip()
    if x in ("", "-"):
        return 0.0
    try:
        return float(x)
    except ValueError:
        return 0.0


def r2(x):
    return round(x + 1e-9, 2)


def main():
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    data = {}
    for key, fn in FILES.items():
        p = base / fn
        if not p.exists():
            raise SystemExit(f"找不到文件：{p}\n请把 4 个导出文件放在同一文件夹，文件名保持为：{', '.join(FILES.values())}")
        rows = read_csv(p)
        missing = [c for c in COL[key].values() if rows and c not in rows[0]]
        if missing:
            raise SystemExit(f"{fn} 缺少列：{missing}。请在脚本顶部「列名映射」中改成你导出文件的列名。")
        data[key] = rows

    O, S, A, B = COL["订单明细"], COL["发货记录"], COL["售后记录"], COL["资金账单"]
    orders, ships, afters, bills = data["订单明细"], data["发货记录"], data["售后记录"], data["资金账单"]
    exc = []  # 异常清单

    def add(no, kind, amount, detail, action):
        exc.append({"订单号": no, "异常类型": kind, "涉及金额": r2(amount), "说明": detail, "建议处理": action})

    # 1. 订单去重
    cnt = Counter(o[O["订单号"]] for o in orders)
    for no, k in cnt.items():
        if k > 1:
            add(no, "订单重复导出", 0, f"订单明细中出现 {k} 次", "统计营业额前先去重，否则收入会被重复计算")
    uniq = {}
    for o in orders:
        uniq.setdefault(o[O["订单号"]], o)

    def cancelled(o):
        st = o[O["订单状态"]]
        return any(w in st for w in UNPAID_WORDS) or (any(w in st for w in CANCELLED_WORDS) and "退款" not in st)

    # 2. 售后
    refunds = defaultdict(list)
    for a in afters:
        st = a[A["售后状态"]]
        if any(w and w in st for w in REFUND_DONE_WORDS if w) or st == "":
            refunds[a[A["订单号"]]].append(a)

    # 3. 发货
    ship_lines = defaultdict(list)
    for s in ships:
        ship_lines[s[S["订单号"]]].append(s)

    paid_not_shipped_amt = 0.0
    refund_shipped_amt = 0.0
    for no, o in uniq.items():
        paid = money(o[O["买家实付"]])
        rs = refunds.get(no, [])
        full = [a for a in rs if "部分" not in a[A["售后类型"]]]
        part = [a for a in rs if "部分" in a[A["售后类型"]]]
        shipped = ship_lines.get(no, [])
        is_cancel = cancelled(o) and not rs
        if not shipped and not is_cancel and not full:
            add(no, "已付款未发货", paid, f"订单状态「{o[O['订单状态']]}」，发货记录中没有该订单", "检查是否漏发；超时未发货可能被平台罚款或赔付")
            paid_not_shipped_amt += paid
        if full and shipped and any("仅退款" in a[A["售后类型"]] for a in full):
            amt = sum(money(a[A["退款金额"]]) for a in full)
            add(no, "仅退款但已发货", amt, f"仅退款 {amt:.2f} 元，但有 {len(shipped)} 条发货记录", "确认买家是否已退回商品；未退回需发起售后申诉或计入损失")
            refund_shipped_amt += amt
        if part:
            amt = sum(money(a[A["退款金额"]]) for a in part)
            add(no, "部分退款", amt, f"买家实付 {paid:.2f} 元，部分退款 {amt:.2f} 元，实际收入 {paid - amt:.2f} 元", "按实付减退款计入收入，不要按原价计")
    sc = Counter(s[S["订单号"]] for s in ships)
    for no, k in sc.items():
        if k > 1:
            add(no, "重复发货记录", 0, f"发货记录中出现 {k} 次", "确认是拆分包裹还是重复导出；重复导出会让发货成本翻倍")
    for no in ship_lines:
        if no not in uniq:
            add(no, "发货无对应订单", 0, "发货记录中的订单号不在订单明细中", "检查导出时间范围是否一致，或是否属于其他店铺")

    # 4. 资金账单
    settled = defaultdict(float)
    refund_back = defaultdict(float)
    fee_rows = defaultdict(list)
    bill_income = bill_out = withdraw = other_out = 0.0
    fee_total = comm_total = 0.0
    for b in bills:
        scene, direction, amt = b[B["动账场景"]], b[B["动账方向"]], money(b[B["动账金额"]])
        no = b[B["订单号"]]
        if "提现" in scene:
            withdraw += amt
            continue
        if direction == "入账":
            bill_income += amt
        else:
            bill_out += amt
        if SETTLE_SCENE_WORD in scene and no:
            settled[no] += amt
            fee_rows[no].append(b)
            fee_total += money(b[B["平台服务费"]])
            comm_total += money(b[B["佣金"]])
        elif REFUND_SCENE_WORD in scene and no:
            refund_back[no] += amt
        elif direction == "出账":
            other_out += amt

    unsettled_amt = 0.0
    for no, o in uniq.items():
        paid = money(o[O["买家实付"]])
        rs = refunds.get(no, [])
        full = [a for a in rs if "部分" not in a[A["售后类型"]]]
        if cancelled(o) and not rs:
            continue
        if not ship_lines.get(no) and not full:
            continue  # 未发货一般不结算，已在「已付款未发货」中提示
        if no not in settled:
            if full:
                continue  # 结算前已全额退款，不结算属正常
            add(no, "已发货未结算", paid, f"买家实付 {paid:.2f} 元，资金账单中没有货款结算入账", "查看平台结算周期或是否被冻结；跨月结算的下月再核")
            unsettled_amt += paid

    fee_over = 0.0
    for no, bl in fee_rows.items():
        o = uniq.get(no)
        if not o:
            add(no, "账单有结算但订单明细无此单", sum(money(b[B["动账金额"]]) for b in bl), "资金账单结算了订单明细中不存在的订单", "检查订单导出时间范围")
            continue
        paid = money(o[O["买家实付"]])
        fee = sum(money(b[B["平台服务费"]]) for b in bl)
        comm = sum(money(b[B["佣金"]]) for b in bl)
        exp_fee, exp_comm = paid * PLATFORM_FEE_RATE, paid * COMMISSION_RATE
        if fee - exp_fee > FEE_TOLERANCE or comm - exp_comm > FEE_TOLERANCE:
            over = max(fee - exp_fee, 0) + max(comm - exp_comm, 0)
            add(no, "平台扣费高于约定费率", over, f"实付 {paid:.2f} 元，平台服务费 {fee:.2f}（按 {PLATFORM_FEE_RATE:.0%} 应为 {exp_fee:.2f}），佣金 {comm:.2f}（按 {COMMISSION_RATE:.0%} 应为 {exp_comm:.2f}）", "在平台账单详情核对扣费项目，必要时发起申诉")
            fee_over += over
        net = sum(money(b[B["动账金额"]]) for b in bl)
        if abs((paid - fee - comm) - net) > 0.02 and len(bl) == 1:
            add(no, "结算金额与扣费对不上", abs((paid - fee - comm) - net), f"实付 {paid:.2f} − 服务费 {fee:.2f} − 佣金 {comm:.2f} = {paid - fee - comm:.2f}，账单动账金额 {net:.2f}", "检查是否有补贴、运费险等其他项目")

    refund_not_back = 0.0
    for no, rs in refunds.items():
        amt = sum(money(a[A["退款金额"]]) for a in rs)
        if no in settled and refund_back.get(no, 0) + 0.01 < amt:
            gap = amt - refund_back.get(no, 0)
            add(no, "退款未在账单扣回", gap, f"售后退款 {amt:.2f} 元，资金账单只扣回 {refund_back.get(no, 0):.2f} 元", "可能下月才扣回，记下来下月核对")
            refund_not_back += gap
    for no, amt in refund_back.items():
        if no not in refunds:
            add(no, "账单扣回退款但售后无记录", amt, f"资金账单扣回 {amt:.2f} 元，售后记录中没有该订单", "核对售后导出是否完整")

    order_rank = ["已付款未发货", "仅退款但已发货", "已发货未结算", "平台扣费高于约定费率", "结算金额与扣费对不上",
                  "退款未在账单扣回", "账单扣回退款但售后无记录", "账单有结算但订单明细无此单", "部分退款",
                  "订单重复导出", "重复发货记录", "发货无对应订单"]
    exc.sort(key=lambda e: (order_rank.index(e["异常类型"]) if e["异常类型"] in order_rank else 99, e["订单号"]))

    valid_orders = [o for o in uniq.values() if not (cancelled(o) and o[O["订单号"]] not in refunds)]
    gross = sum(money(o[O["买家实付"]]) for o in valid_orders)
    refund_total = sum(money(a[A["退款金额"]]) for rs in refunds.values() for a in rs)
    summary = {
        "工具版本": VERSION,
        "订单明细行数": len(orders),
        "去重后订单数": len(uniq),
        "有效订单数（剔除未付款关闭）": len(valid_orders),
        "有效订单买家实付合计": r2(gross),
        "售后退款合计": r2(refund_total),
        "资金账单入账合计": r2(bill_income),
        "资金账单出账合计（不含提现）": r2(bill_out),
        "其中平台服务费合计": r2(fee_total),
        "其中佣金合计": r2(comm_total),
        "提现合计": r2(withdraw),
        "已结算订单货款净额（入账-退款扣回）": r2(sum(settled.values()) - sum(refund_back.values())),
        "异常条数": len(exc),
        "异常分类统计": dict(Counter(e["异常类型"] for e in exc)),
        "重点金额": {
            "已付款未发货涉及金额": r2(paid_not_shipped_amt),
            "仅退款但已发货涉及金额": r2(refund_shipped_amt),
            "已发货未结算涉及金额": r2(unsettled_amt),
            "平台多扣费用": r2(fee_over),
            "退款未扣回金额": r2(refund_not_back),
        },
    }
    summary["重点金额"]["需要跟进的金额合计"] = r2(paid_not_shipped_amt + refund_shipped_amt + unsettled_amt + fee_over + refund_not_back)

    out = base / "对账结果"
    out.mkdir(exist_ok=True)
    with open(out / "异常清单.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["订单号", "异常类型", "涉及金额", "说明", "建议处理"])
        w.writeheader()
        for e in exc:
            e = dict(e); e["订单号"] = "\t" + e["订单号"]  # 防止 Excel 把长订单号变成科学计数法
            w.writerow(e)
    with open(out / "对账汇总.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    lines = ["# 月底对账报告", "", f"工具版本 {VERSION}。所有金额单位：元。", "", "## 总览", ""]
    for k, v in summary.items():
        if isinstance(v, dict):
            continue
        lines.append(f"- {k}：{v}")
    lines += ["", "## 异常分类", ""]
    for k, v in summary["异常分类统计"].items():
        lines.append(f"- {k}：{v} 条")
    lines += ["", "## 需要跟进的金额", ""]
    for k, v in summary["重点金额"].items():
        lines.append(f"- {k}：{v:.2f}")
    lines += ["", "## 异常明细（前 50 条，完整清单见 异常清单.csv）", "", "| 订单号 | 异常类型 | 涉及金额 | 说明 |", "| --- | --- | --- | --- |"]
    for e in exc[:50]:
        lines.append(f"| {e['订单号']} | {e['异常类型']} | {e['涉及金额']:.2f} | {e['说明']} |")
    (out / "对账报告.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"对账完成：共发现 {len(exc)} 条异常，需要跟进的金额合计 {summary['重点金额']['需要跟进的金额合计']:.2f} 元")
    for k, v in summary["异常分类统计"].items():
        print(f"  - {k}：{v} 条")
    print(f"结果已保存到：{out}")


if __name__ == "__main__":
    main()
