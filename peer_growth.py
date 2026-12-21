from datetime import date, timedelta
from math import isfinite
from urllib.error import HTTPError, URLError

import pandas as pd
import streamlit as st

from sec_data import read_sec_json


def get_revenue_periods(report, contact):
    """读取同一份 10-K 中，同一营收指标的两个连续完整财年。"""
    url = (
        "https://data.sec.gov/api/xbrl/companyfacts/"
        f"CIK{report['CIK']:010d}.json"
    )
    facts = read_sec_json(url, contact)
    gaap = facts.get("facts", {}).get("us-gaap", {})
    report_end = date.fromisoformat(report["财年结束日期"])

    for tag in (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ):
        records = gaap.get(tag, {}).get("units", {}).get("USD", [])
        annual = {}

        for record in records:
            if record.get("accn") != report["提交编号"]:
                continue
            if not record.get("start") or not record.get("end"):
                continue

            start = date.fromisoformat(record["start"])
            end = date.fromisoformat(record["end"])
            amount = record.get("val")

            if not 350 <= (end - start).days + 1 <= 380:
                continue
            if not isinstance(amount, (int, float)) or not isfinite(amount):
                continue

            annual.setdefault(end, set()).add((start, amount))

        current = annual.get(report_end, set())
        if len(current) != 1:
            continue

        current_start, current_amount = next(iter(current))
        previous_end = current_start - timedelta(days=1)
        previous = annual.get(previous_end, set())
        if len(previous) == 1:
            previous_start, previous_amount = next(iter(previous))
            return [
                (previous_start, previous_end, previous_amount),
                (current_start, report_end, current_amount),
            ]

    return None


def show_peer_growth(data, report, contact):
    st.subheader("与同行比较营收增长")

    if "order_date" not in data.columns or "revenue" not in data.columns:
        st.info("上传含 order_date 和 revenue 两列的销售表，即可进行同期对比。")
        return

    try:
        periods = get_revenue_periods(report, contact)
    except (HTTPError, URLError, TimeoutError, ValueError):
        st.warning("暂时无法读取同行的两年营收，请稍后重试。")
        return

    if periods is None:
        st.info("这份年报中未匹配到同一指标下两个连续完整财年的营收。")
        return

    dates = pd.to_datetime(data["order_date"], errors="coerce")
    amounts = pd.to_numeric(data["revenue"], errors="coerce")
    amounts = amounts.where(amounts.abs().ne(float("inf")))

    rows = []
    user_totals = []
    peer_totals = []
    complete_amounts = True

    for label, (start, end, peer_amount) in zip(("上个财年", "本财年"), periods):
        # 右侧使用次日零点，结束日当天含时间的订单也会计入。
        mask = (dates >= pd.Timestamp(start)) & (
            dates < pd.Timestamp(end + timedelta(days=1))
        )
        period_amounts = amounts[mask]
        known_total = period_amounts.sum(min_count=1)
        missing = int(period_amounts.isna().sum())

        if period_amounts.empty or missing:
            complete_amounts = False

        rows.append({
            "期间": label,
            "开始日期": start.isoformat(),
            "结束日期": end.isoformat(),
            "我的订单数": len(period_amounts),
            "缺失金额数": missing,
            "我的已知销售额（原表单位）": known_total,
            "同行营收（亿美元）": round(peer_amount / 1e8, 2),
        })
        user_totals.append(known_total)
        peer_totals.append(peer_amount)

    st.dataframe(rows, hide_index=True)

    peer_previous, peer_current = peer_totals
    if peer_previous <= 0:
        st.info("同行上年营收小于或等于零，无法计算常规同比增长率。")
        return

    peer_growth = (peer_current - peer_previous) / peer_previous * 100
    st.metric("同行营收同比", f"{peer_growth:+.1f}%")

    if dates.isna().any():
        st.info("销售表中有无法识别的订单日期，请补全后再比较增长率。")
        return

    if not complete_amounts:
        st.info(
            "请按表中列出的两个财年补齐销售数据。"
            "当前至少有一个期间没有订单，或有订单缺少金额。"
        )
        return

    # 有交易记录不代表导出了整个财年，让用户确认数据覆盖范围。
    confirmed = st.checkbox(
        "我确认上传的是这两个完整财年的全部销售记录，且两年的币种和统计口径一致。",
        key=f"growth_coverage_{report['CIK']}_{report['提交编号']}_"
            f"{pd.util.hash_pandas_object(data[['order_date', 'revenue']], index=False).sum()}",
    )
    if not confirmed:
        return

    previous, current = user_totals
    if previous <= 0:
        st.info("你的上年销售额小于或等于零，无法计算常规同比增长率。")
        return

    user_growth = (current - previous) / previous * 100
    gap = user_growth - peer_growth

    left, right = st.columns(2)
    left.metric("我的销售额同比", f"{user_growth:+.1f}%")
    right.metric("与同行相差", f"{gap:+.1f} 个百分点")
    with st.expander("解读对比结果"):
        previous_count = rows[0]["我的订单数"]
        current_count = rows[1]["我的订单数"]

        previous_average = previous / previous_count
        current_average = current / current_count

        company_name = report["公司"]

        if abs(gap) < 0.05:
            comparison = f"与 {company_name} 的增速基本持平"
        elif gap > 0:
            comparison = f"比 {company_name} 高 {gap:.1f} 个百分点"
        else:
            comparison = f"比 {company_name} 低 {abs(gap):.1f} 个百分点"

        st.write(
            f"你的销售额从 {previous:,.2f} 变为 {current:,.2f}，"
            f"同比 {user_growth:+.1f}%，{comparison}。"
        )

        st.write(
            f"订单数从 {previous_count} 笔变为 {current_count} 笔，"
            f"平均每单销售额从 {previous_average:,.2f} "
            f"变为 {current_average:,.2f}（原表单位）。"
        )

        if current_count == previous_count:
            if current > previous:
                st.write("两期订单数相同，销售额增长全部来自平均每单金额上升。")
            elif current < previous:
                st.write("两期订单数相同，销售额下降全部来自平均每单金额下降。")
            else:
                st.write("两期的订单数、平均每单金额和销售额均相同。")
        else:
            # 将销售额差额拆成两部分，两项相加等于总变化。
            count_effect = (current_count - previous_count) * (
                previous_average + current_average
            ) / 2
            average_effect = (current_average - previous_average) * (
                previous_count + current_count
            ) / 2

            st.write(
                f"按两期平均值拆分，订单数变化贡献 {count_effect:+,.2f}，"
                f"平均每单金额变化贡献 {average_effect:+,.2f}，"
                f"合计销售额变化 {current - previous:+,.2f}（原表单位）。"
            )