from sales_knowledge import retrieve_documents
import json
from contextlib import closing
import sqlite3
import pandas as pd
import streamlit as st
import os
from openai import OpenAI, OpenAIError

st.title("AI Data Analyst Agent")

uploaded_file = st.file_uploader("上传销售数据", type=["csv"])

with st.expander("销售指标问答（RAG）"):
    with st.form("sales_knowledge_form"):
        knowledge_question = st.text_input(
            "你想了解哪个销售指标？",
            placeholder="为什么平均销售额要跳过空值？",
            max_chars=300,
        )
        ask_knowledge = st.form_submit_button("查询指标说明")

    if ask_knowledge:
        st.session_state.pop("rag_result", None)
        question_text = knowledge_question.strip()

        if not question_text:
            st.info("请先输入一个问题。")
        elif not os.getenv("OPENAI_API_KEY"):
            st.warning("请先在启动项目的终端设置 OPENAI_API_KEY。")
        else:
            try:
                with st.spinner("正在查找资料并生成回答…"):
                    client = OpenAI()
                    documents = retrieve_documents(question_text, client)
                    context = "\n\n".join(
                        f"{doc['title']}：{doc['text']}" for doc in documents
                    )

                    response = client.responses.create(
                        model="gpt-5-mini",
                        instructions=(
                            "用用户提问的语言简短回答。"
                            "只依据参考资料中与问题相关的内容。"
                            "如果资料无法回答，请明确说明资料不足。"
                            "不要编造销售数据。"
                        ),
                        input=f"参考资料：\n{context}\n\n用户问题：{question_text}",
                    )

                answer = response.output_text.strip()
                if answer:
                    st.session_state["rag_result"] = (answer, documents)
                else:
                    st.info("这次没有生成回答，请重试。")
            except OpenAIError:
                st.error("查询失败。请检查 API 配置和网络后重试。")
    rag_result = st.session_state.get("rag_result")
    if rag_result is not None:
        answer, documents = rag_result
        st.markdown(answer)
        with st.popover("查看检索原文"):
            for doc in documents:
                st.markdown(f"**{doc['title']}**")
                st.write(doc["text"])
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

    categories = data["category"].astype("string")
    category_options = [None, *sorted(categories.dropna().unique())]

    selected_category = st.selectbox(
        "选择商品类别",
        options=category_options,
        format_func=lambda category: "全部类别" if category is None else category,
    )

    if selected_category is not None:
        data = data.loc[categories.eq(selected_category)]
    st.subheader("数据预览")
    st.dataframe(data.head(5))
    st.download_button(
        "下载当前筛选结果",
        data=data.to_csv(index=False).encode("utf-8-sig"),
        file_name="filtered_sales.csv",
        mime="text/csv",
    )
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
    chart_sales = category_sales.dropna()
    if chart_sales.empty:
        st.info("当前类别没有可绘制的销售额。")
    else:
        st.bar_chart(chart_sales)
    with st.expander("用 SQL 回答销售问题", expanded=True):
        st.caption("可问分类销售额、销售额前几名或缺失金额。查询使用当前筛选的订单。")

        summary_query = """
        SELECT category, COUNT(*) AS order_count,
               SUM(revenue) AS known_revenue
        FROM sales
        GROUP BY category
        """.strip()

        queries = {
            "summary": summary_query
            + "\nORDER BY known_revenue DESC, category",

            "top": summary_query
            + "\nHAVING COUNT(revenue) > 0"
            + "\nORDER BY known_revenue DESC, category"
            + "\nLIMIT ?",

                        "average": """
        SELECT COUNT(revenue) AS known_order_count,
               ROUND(AVG(revenue), 2) AS average_revenue
        FROM sales
        """.strip(),

            "average_by_category": """
        SELECT category,
               COUNT(revenue) AS known_order_count,
               ROUND(AVG(revenue), 2) AS average_revenue
        FROM sales
        GROUP BY category
        ORDER BY average_revenue DESC, category
        """.strip(),
            "missing": """
        SELECT category, COUNT(*) AS missing_revenue_count
        FROM sales
        WHERE revenue IS NULL
        GROUP BY category
        ORDER BY missing_revenue_count DESC, category
        """.strip(),
        }

        with st.form("sales_sql_question"):
            question = st.text_input(
                "输入销售问题",
                placeholder="卖得最好的三类商品是哪些？",
                max_chars=300,
            )
            submitted = st.form_submit_button("查询")

        if submitted:
            st.session_state.pop("sales_sql_plan", None)

            if not question.strip():
                st.info("请先输入一个销售问题。")
            elif not os.getenv("OPENAI_API_KEY"):
                st.warning("请先在启动项目的终端设置 OPENAI_API_KEY。")
            else:
                try:
                    with st.spinner("正在理解你的问题…"):
                        response = OpenAI().responses.create(
                            model="gpt-5-mini",
                            instructions=(
                                "把用户的销售问题归类。"
                                "summary：查看各类别的销售额汇总。"
                                "top：按已知销售额对商品类别排名，提取前几名。"
                                "missing：查找哪些类别有订单缺少销售额。"
                                "average：计算当前筛选范围内整体的平均单笔销售额。"
                                "average_by_category：计算每个商品类别的平均单笔销售额。"
                                "需要日期、地区、额外筛选或其他统计时，返回 unsupported。"
                                "top 未指定数量时使用 5，指定的数量须在 1 到 99 之间。"
                                "其余意图的 limit 填 1。"
                            ),
                            input=question.strip(),
                            text={"format": {
                                "type": "json_schema",
                                "name": "sales_question",
                                "strict": True,
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "intent": {
                                            "type": "string",
                                            "enum": [
                                                "summary", "top", "missing",
                                                "average", "average_by_category",
                                                "unsupported",
                                            ],
                                        },
                                        "limit": {"type": "integer"},
                                    },
                                    "required": ["intent", "limit"],
                                    "additionalProperties": False,
                                },
                            }},
                        )
                    st.session_state["sales_sql_plan"] = json.loads(response.output_text)
                except (OpenAIError, json.JSONDecodeError):
                    st.error("暂时无法理解这个问题。请检查 API 配置后重试。")

        plan = st.session_state.get("sales_sql_plan")

        if plan is not None:
            intent = plan["intent"]
            limit = plan["limit"]

            if intent not in queries:
                st.info("目前支持分类销售额、销售额排名和缺失金额这三类问题。")
            elif intent == "top" and not 1 <= limit <= 99:
                st.info("请输入 1 到 99 之间的排名数量。")
            else:
                query = queries[intent]
                parameters = (limit,) if intent == "top" else ()
                sql_data = pd.DataFrame({
                    "category": data["category"],
                    "revenue": revenue,
                })

                with closing(sqlite3.connect(":memory:")) as connection:
                    sql_data.to_sql("sales", connection, index=False)
                    sql_result = pd.read_sql_query(query, connection, params=parameters)

                st.code(query, language="sql")
                if intent == "top":
                    st.caption(f"排名数量参数：{limit}")

                if sql_result.empty:
                    st.info("当前筛选范围内没有符合条件的记录。")
                else:
                    st.dataframe(sql_result, hide_index=True)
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