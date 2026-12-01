import pandas as pd
import streamlit as st
import os
from openai import OpenAI, OpenAIError

st.title("AI Data Analyst Agent")

uploaded_file = st.file_uploader("上传销售数据", type=["csv"])

if uploaded_file is not None:
    try:
        data = pd.read_csv(uploaded_file)
    except pd.errors.EmptyDataError:
        st.error("这个 CSV 是空的。请上传包含表头和订单数据的 CSV。")
        st.stop()
    except (pd.errors.ParserError, UnicodeDecodeError):
        st.error("无法读取这个 CSV。请检查格式，或重新导出为 UTF-8 CSV。")
        st.stop()

    required_columns = {"category", "revenue"}
    missing_columns = required_columns - set(data.columns)

    if missing_columns:
        st.error(f"CSV 缺少必要的列：{', '.join(sorted(missing_columns))}")
        st.stop()

    if data.empty:
        st.error("这个 CSV 只有表头，没有订单数据。")
        st.stop()

    st.subheader("数据预览")
    st.dataframe(data.head(5))
    revenue = pd.to_numeric(data["revenue"], errors="coerce")
    missing_count = revenue.isna().sum()

    st.subheader("销售概况")

    if revenue.notna().any():
        st.metric("已知销售额合计", f"{revenue.sum():,.2f}")
    else:
        st.info("这份文件没有可计算的销售额。")

    st.metric("销售额缺失或无效的订单数", int(missing_count))
    st.subheader("按类别统计销售额")

    category_sales = revenue.groupby(data["category"]).sum(min_count=1)
    category_sales = category_sales.sort_values(ascending=False)

    st.dataframe(category_sales.rename("已知销售额").to_frame())
    st.bar_chart(category_sales.dropna())
    st.subheader("分析摘要")

    if st.button("生成分析摘要"):
        known_sales = category_sales.dropna()

        if revenue.notna().any():
            st.write(f"已知销售额合计为 {revenue.sum():,.2f}。")
        else:
            st.write("这份文件没有可计算的销售额。")

        if not known_sales.empty:
            highest_sales = known_sales.max()
            top_categories = known_sales[known_sales == highest_sales]
            category_names = "、".join(top_categories.index.astype(str))
            st.write(f"已知销售额最高的类别为 {category_names}，金额为 {highest_sales:,.2f}。")

        st.write(f"有 {missing_count} 笔订单的销售额缺失或无效。")
    st.subheader("AI 销售报告")

    if st.button("生成 AI 报告"):
        if not os.getenv("OPENAI_API_KEY"):
            st.warning("请先在启动程序的终端设置 OPENAI_API_KEY。")
        elif not revenue.notna().any():
            st.info("这份文件没有可计算的销售额。")
        else:
            missing_by_category = revenue.isna().groupby(data["category"], dropna=False).sum()
            missing_by_category = missing_by_category[missing_by_category > 0]
            summary = (
                f"订单数：{len(data)}\n"
                f"已知销售额合计：{revenue.sum():,.2f}\n"
                f"销售额缺失或无效的订单数：{missing_count}\n"
                f"各类别已知销售额：\n{category_sales.dropna().to_string()}\n"
                f"按类别统计的销售额缺失或无效订单数：\n{missing_by_category.to_string()}"
            )

            try:
                with st.spinner("正在生成报告…"):
                    response = OpenAI().responses.create(
                        model="gpt-5-mini",
                        instructions=(
                            "根据提供的统计数据，写一份简短的中文销售报告。"
                            "概括销售表现、说明缺失数据的影响，并给出一条后续建议。"
                            "只使用提供的数字，不推测缺失金额或销售原因。"
                        ),
                        input=summary,
                    )
                st.markdown(response.output_text)
            except OpenAIError as error:
                st.error(f"HTTP {getattr(error, 'status_code', '未知')}，请求编号：{getattr(error, 'request_id', None) or '未返回'}")