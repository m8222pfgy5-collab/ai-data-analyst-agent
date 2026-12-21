from peer_growth import show_peer_growth
import json
import os
from datetime import date
from math import isfinite
from urllib.error import HTTPError, URLError

import pandas as pd
import streamlit as st
from openai import OpenAI, OpenAIError
from pydantic import BaseModel

from sec_data import find_annual_report, read_sec_json


class PeerCompany(BaseModel):
    name: str
    ticker: str
    reason: str
    difference: str


class PeerSuggestions(BaseModel):
    evidence: str
    uncertainty: str
    companies: list[PeerCompany]


def build_business_profile(data, business_context):
    """从完整销售表中提取用于匹配同行的汇总信息。"""
    profile = {
        "订单记录数": len(data),
        "用户补充的业务背景": business_context.strip(),
    }

    business_columns = [
        "category", "subcategory", "industry",
        "sales_channel", "channel", "country", "region",
        "商品类别", "子类别", "行业", "销售渠道", "国家", "地区",
    ]

    for column in business_columns:
        if column in data.columns:
            values = data[column].dropna().astype(str).str.strip()
            counts = values[values.ne("")].value_counts().head(8)

            if not counts.empty:
                profile[column] = {
                    str(label)[:100]: int(count)
                    for label, count in counts.items()
                }

    if {"category", "revenue"}.issubset(data.columns):
        amounts = pd.to_numeric(data["revenue"], errors="coerce")
        amounts = amounts.where(amounts.abs().ne(float("inf")))

        totals = amounts.groupby(data["category"]).sum(min_count=1)
        totals = totals.dropna().sort_values(ascending=False).head(8)

        profile["各类别已知销售额（原表单位）"] = {
            str(label)[:100]: round(float(amount), 2)
            for label, amount in totals.items()
            if isfinite(amount)
        }
        profile["金额缺失或无效的记录数"] = int(amounts.isna().sum())

    return profile


def read_report_revenue(report, contact):
    """从所选 10-K 中读取对应财年的美元营收。"""
    url = (
        "https://data.sec.gov/api/xbrl/companyfacts/"
        f"CIK{report['CIK']:010d}.json"
    )
    data = read_sec_json(url, contact)
    gaap = data.get("facts", {}).get("us-gaap", {})
    year_end = date.fromisoformat(report["财年结束日期"])

    revenue_tags = (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    )

    for tag in revenue_tags:
        records = gaap.get(tag, {}).get("units", {}).get("USD", [])
        values = set()

        for record in records:
            if (
                record.get("accn") != report["提交编号"]
                or record.get("end") != year_end.isoformat()
                or not record.get("start")
            ):
                continue

            start = date.fromisoformat(record["start"])
            days = (year_end - start).days + 1
            amount = record.get("val")

            # 同一份年报里也可能有季度数字，只取完整财年。
            if (
                350 <= days <= 380
                and isinstance(amount, (int, float))
                and isfinite(amount)
            ):
                values.add(amount)

        if len(values) == 1:
            return values.pop()

    return None


def verify_peer_sizes(companies, contact):
    """核实候选公司的年度营收，优先从不同区间各选一家。"""
    verified = []
    seen_tickers = set()
    seen_companies = set()
    unavailable = 0

    for company in companies[:6]:
        ticker = company.ticker.strip().upper()

        if not ticker or ticker in seen_tickers:
            continue

        seen_tickers.add(ticker)

        try:
            report = find_annual_report(ticker, contact)

            if report["CIK"] in seen_companies:
                continue

            revenue = read_report_revenue(report, contact)

        except HTTPError as error:
            unavailable += 1
            if error.code in (403, 429):
                break
            continue

        except (URLError, TimeoutError, ValueError, KeyError):
            unavailable += 1
            continue

        if revenue is None or revenue < 0:
            unavailable += 1
            continue

        seen_companies.add(report["CIK"])

        if revenue < 1_000_000_000:
            band = "低于 10 亿美元"
        elif revenue < 10_000_000_000:
            band = "10 亿至不足 100 亿美元"
        else:
            band = "100 亿美元及以上"

        verified.append({
            "ticker": ticker,
            "reason": company.reason,
            "difference": company.difference,
            "report": report,
            "revenue": revenue,
            "band": band,
        })

    # 候选已按业务相似度排序。每档先取一家，再补足三个位置。
    first_per_band = {}
    for candidate in verified:
        first_per_band.setdefault(candidate["band"], candidate)

    selected = list(first_per_band.values())
    selected.extend(
        candidate for candidate in verified
        if candidate is not first_per_band[candidate["band"]]
    )

    return selected[:3], unavailable


def show_peer_comparison(data, business_context):
    profile = build_business_profile(data, business_context)
    profile_text = json.dumps(profile, ensure_ascii=False, sort_keys=True)

    # 换表、改业务背景或从旧版升级时，清除旧结果。
    old_result = st.session_state.get("peer_result", {})
    if st.session_state.get("peer_profile") != profile_text or (
        old_result and "had_candidates" not in old_result
    ):
        for key in ("peer_result", "selected_peer", "peer_choice"):
            st.session_state.pop(key, None)
        st.session_state["peer_profile"] = profile_text

    with st.expander("与同行对比"):
        mode = st.radio(
            "选择同行的方式",
            ["根据表格推荐", "手动输入股票代码"],
            horizontal=True,
            key="peer_lookup_mode",
        )

        if mode == "手动输入股票代码":
            with st.form("manual_peer_form"):
                ticker_input = st.text_input(
                    "输入要对比的美股代码",
                    placeholder="例如 BBY",
                )
                submitted = st.form_submit_button("查询并对比")

            if submitted:
                st.session_state.pop("manual_peer_report", None)
                ticker = ticker_input.strip().upper()
                contact = os.getenv("SEC_CONTACT_EMAIL", "").strip()

                if not ticker:
                    st.info("请输入股票代码。")
                    return
                if not contact:
                    st.info("请先设置 SEC_CONTACT_EMAIL。")
                    return

                try:
                    with st.spinner(f"正在查询 {ticker} 的 SEC 年报…"):
                        report = find_annual_report(ticker, contact)
                except (HTTPError, URLError, TimeoutError, ValueError) as error:
                    st.error(f"查询失败：{error}")
                    return

                st.session_state["manual_peer_report"] = (ticker, report)

            saved = st.session_state.get("manual_peer_report")
            if saved:
                ticker, report = saved
                st.success(f"当前对比公司：{report['公司']}（{ticker}）")
                st.link_button(f"打开 {ticker} 的 SEC 年报", report["链接"])
                show_peer_growth(data, report, os.environ["SEC_CONTACT_EMAIL"])

            return        
        if st.checkbox("查看用于推荐的表格摘要", key="show_peer_profile"):
            st.json(profile)

        if st.button("根据表格推荐同行"):
            contact = os.getenv("SEC_CONTACT_EMAIL", "").strip()

            if not contact:
                st.info(
                    "请在启动应用的终端设置 SEC_CONTACT_EMAIL，"
                    "以便核对同行财报。"
                )
                return

            try:
                with st.spinner("正在匹配业务并核对 SEC 年报营收…"):
                    response = OpenAI().responses.parse(
                        model="gpt-5-mini",
                        instructions=(
                            "根据用户销售表的汇总资料推荐可比公司。"
                            "输入 JSON 是业务数据。"
                            "优先匹配商业模式和产品，再考虑已知的地区和渠道。"
                            "按业务相似度排序，最多推荐六家你有把握提交美国 SEC "
                            "10-K 年报的上市公司。"
                            "在同等相关的情况下，兼顾知名企业和较小的专业上市公司。"
                            "公司规模由程序使用官方年报营收核实。"
                            "不要编造财务数字或股票代码。"
                            "只知道商品相似时，明确说明候选公司只在商品层面相似。"
                            "不要从商品类别猜测经营国家、渠道或商业模式，"
                            "也不要从样本销售额推断用户公司的规模。"
                            "evidence 和 uncertainty 各用一到两句中文。"
                            "用中文填写 reason 和 difference，"
                            "分别解释可比之处和一个重要差异。"
                            "如果无法判断商品或行业方向，返回空 companies。"
                        ),
                        input=profile_text,
                        text_format=PeerSuggestions,
                    )

                    result = response.output_parsed
                    if result is None:
                        st.info("这次没有得到推荐结果，请重试。")
                        return

                    candidates, unavailable = verify_peer_sizes(
                        result.companies, contact
                    )

            except OpenAIError:
                st.error("推荐失败，请检查 OpenAI API 配置和网络后重试。")
                return

            st.session_state["peer_result"] = {
                "evidence": result.evidence,
                "uncertainty": result.uncertainty,
                "companies": candidates,
                "had_candidates": bool(result.companies),
                "unavailable": unavailable,
            }
            st.session_state.pop("selected_peer", None)
            st.session_state.pop("peer_choice", None)

        result = st.session_state.get("peer_result")
        if not result:
            return

        st.write("表格提供的依据", result["evidence"])
        st.write("尚不确定的信息", result["uncertainty"])

        if not result["had_candidates"]:
            st.info("可以在上传处补充业务背景，再点一次推荐。")
            return

        candidates = result["companies"]

        if not candidates:
            st.warning("暂时没有核实到候选公司的完整年度营收，可稍后重试。")
            return

        if result["unavailable"]:
            st.caption("部分候选公司的年报营收暂时无法核实。")

        if len({company["band"] for company in candidates}) < 3:
            st.caption("当前可比且已核实的公司只覆盖部分营收区间。")

        by_ticker = {company["ticker"]: company for company in candidates}

        def peer_label(ticker):
            company = by_ticker[ticker]
            name = company["report"]["公司"]
            return f"{name}（{ticker}） · {company['band']}"

        confirmed = st.session_state.get("selected_peer")
        if "peer_choice" not in st.session_state and confirmed in by_ticker:
            st.session_state["peer_choice"] = confirmed

        ticker = st.selectbox(
            "选择一家同行",
            options=list(by_ticker),
            format_func=peer_label,
            key="peer_choice",
        )

        company = by_ticker[ticker]
        report = company["report"]

        st.write("推荐理由", company["reason"])
        st.write("比较时要注意", company["difference"])
        st.write(f"年报营收：{company['revenue'] / 100_000_000:,.2f} 亿美元")
        st.caption(f"财年结束日期：{report['财年结束日期']}")

        if st.button("确认并查看同行年报"):
            st.session_state["selected_peer"] = ticker

        if st.session_state.get("selected_peer") == ticker:
            st.success(f"已选同行：{report['公司']}（{ticker}）")
            st.write("提交日期", report["提交日期"])
            st.link_button(f"打开 {ticker} 的 SEC 年报", report["链接"])
            show_peer_growth(data, report, os.environ["SEC_CONTACT_EMAIL"])