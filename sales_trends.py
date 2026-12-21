import pandas as pd
import streamlit as st


def compare_periods(current, previous):
    """返回金额变化和变化率。上期为零时，变化率无法计算。"""
    change = current - previous
    rate = None if previous == 0 else change / previous * 100
    return change, rate


def show_sales_trends(data):
    st.subheader("月度销售趋势")

    if "order_date" not in data.columns:
        st.info("上传含 order_date 列的 CSV 即可查看月度趋势。")
        return

    sales = data.copy()
    dates = pd.to_datetime(sales["order_date"], errors="coerce")
    invalid_dates = int(dates.isna().sum())
    if invalid_dates:
        st.caption(f"有 {invalid_dates} 行日期缺失或无效，未计入月度趋势。")

    sales["月份"] = dates.dt.to_period("M")
    sales["revenue"] = pd.to_numeric(sales["revenue"], errors="coerce")
    sales = sales.dropna(subset=["月份"])

    if sales.empty:
        st.info("当前筛选范围内没有有效日期。")
        return

    monthly = sales.groupby("月份")["revenue"].sum(min_count=1)
    calendar = pd.period_range(monthly.index.min(), monthly.index.max(), freq="M")
    chart = monthly.reindex(calendar).rename("已知销售额")
    chart.index = calendar.to_timestamp()
    st.line_chart(chart)

    months = list(reversed(monthly.index))
    month = st.selectbox("选择要分析的月份", months, format_func=str)
    previous_month = month - 1
    current = monthly.loc[month]
    previous = monthly.get(previous_month, float("nan"))

    current_orders = sales[sales["月份"] == month]
    missing = int(current_orders["revenue"].isna().sum())
    st.caption(f"{month} 共 {len(current_orders)} 笔订单，其中 {missing} 笔金额缺失或无效。")

    if pd.isna(current):
        st.info("所选月份没有可计算的销售额。")
        return

    st.metric("本月已知销售额", f"{current:,.2f}")

    if pd.isna(previous):
        st.info(f"{previous_month} 没有可计算的销售额，无法进行环比。")
        return

    change, rate = compare_periods(current, previous)
    left, right = st.columns(2)
    left.metric("较上月变化金额", f"{change:+,.2f}")
    right.metric("环比变化率", "上月为零，无法计算" if rate is None else f"{rate:+.1f}%")

    st.markdown("**各类别较上月的变化**")
    pair = sales[sales["月份"].isin([previous_month, month])]
    groups = pair.groupby(["category", "月份"], dropna=False)["revenue"]
    amounts = groups.sum(min_count=1).unstack()
    counts = groups.size().unstack()

    # 某月没有该类别的订单时，已记录销售额为零。
    # 有订单但金额全部缺失时，保留空值。
    amounts = amounts.where(counts.notna(), 0)
    details = amounts[[previous_month, month]].copy()
    details.columns = ["上月已知销售额", "本月已知销售额"]
    details["变化金额"] = details["本月已知销售额"] - details["上月已知销售额"]
    st.dataframe(details.sort_values("变化金额"), use_container_width=True)
    st.caption("表中空值表示该类别当月有订单，但金额全部缺失。")