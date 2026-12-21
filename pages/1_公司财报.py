from sec_data import find_annual_report, read_sec_json
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import streamlit as st


@st.cache_data(ttl=3600, show_spinner=False)
def read_sec_json(url, contact):
    request = Request(
        url,
        headers={"User-Agent": f"AI Data Analyst Agent {contact}"},
    )
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def find_annual_report(ticker, contact):
    companies = read_sec_json(
        "https://www.sec.gov/files/company_tickers.json", contact
    )
    company = next(
        (item for item in companies.values() if item["ticker"] == ticker),
        None,
    )
    if company is None:
        raise ValueError(f"SEC 公司列表里没有找到 {ticker}，请检查股票代码。")

    cik = int(company["cik_str"])
    company_data = read_sec_json(
        f"https://data.sec.gov/submissions/CIK{cik:010d}.json", contact
    )
    recent = company_data["filings"]["recent"]

    annual_reports = [
        i for i, form in enumerate(recent["form"]) if form == "10-K"
    ]
    if not annual_reports:
        raise ValueError(f"{ticker} 的近期提交记录中没有找到 10-K 年报。")

    latest = max(annual_reports, key=lambda i: recent["filingDate"][i])
    accession = recent["accessionNumber"][latest].replace("-", "")
    document = recent["primaryDocument"][latest]

    return {
        "公司": company_data["name"],
        "CIK": cik,
        "提交编号": recent["accessionNumber"][latest],
        "财年结束日期": recent["reportDate"][latest],
        "提交日期": recent["filingDate"][latest],
        "链接": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}",
    }

def show_financial_comparison(report, contact):
    from datetime import date, timedelta

    st.subheader("最近两个财年的业绩对比")

    url = (
        "https://data.sec.gov/api/xbrl/companyfacts/"
        f"CIK{report['CIK']:010d}.json"
    )
    try:
        facts = read_sec_json(url, contact)
    except (URLError, TimeoutError, ValueError):
        st.warning("已找到年报，但暂时无法读取财务数字。可以打开上方原文查看。")
        return

    gaap = facts.get("facts", {}).get("us-gaap", {})
    report_end = date.fromisoformat(report["财年结束日期"])

    metrics = {
        "营收": [
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
        ],
        "净利润": ["NetIncomeLoss"],
    }

    rows = []
    for label, tags in metrics.items():
        for tag in tags:
            records = gaap.get(tag, {}).get("units", {}).get("USD", [])
            annual = {}

            for record in records:
                if record.get("accn") != report["提交编号"] or "start" not in record:
                    continue

                start = date.fromisoformat(record["start"])
                end = date.fromisoformat(record["end"])

                # 兼容 52 周和 53 周财年，同时排除季度和半年数据。
                if 350 <= (end - start).days <= 380:
                    annual[end] = (start, record["val"])

            if report_end not in annual:
                continue

            current_start, current = annual[report_end]
            previous_end = current_start - timedelta(days=1)
            if previous_end not in annual:
                continue

            _, previous = annual[previous_end]
            growth = "上年为零，无法计算"
            if previous > 0:
                growth = f"{(current - previous) / previous:+.1%}"
            elif previous < 0:
                growth = "上年为亏损，见金额变化"

            rows.append({
                "指标": label,
                f"{previous_end.year} 财年（亿美元）": round(previous / 1e8, 2),
                f"{report_end.year} 财年（亿美元）": round(current / 1e8, 2),
                "变化金额（亿美元）": round((current - previous) / 1e8, 2),
                "同比": growth,
            })
            break

    if rows:
        st.dataframe(rows, hide_index=True)

    found = {row["指标"] for row in rows}
    for label in metrics:
        if label not in found:
            st.caption(f"{label}：这份年报中未匹配到两个连续完整财年的美元数据。")
st.title("公司财报查询")

with st.form("annual_report_search"):
    ticker = st.text_input("输入美股代码", value="AAPL").strip().upper()
    submitted = st.form_submit_button("查询最新年报")

if submitted:
    contact = os.getenv("SEC_CONTACT_EMAIL", "").strip()

    if not ticker:
        st.info("请先输入股票代码，例如 AAPL。")
    elif not contact:
        st.info("请先在 PowerShell 设置 SEC_CONTACT_EMAIL，再重新启动应用。")
    else:
        try:
            with st.spinner("正在查询 SEC 年报…"):
                report = find_annual_report(ticker, contact)
        except HTTPError as error:
            st.error(f"SEC 返回 HTTP {error.code}。请检查联系邮箱设置，稍后重试。")
        except (URLError, TimeoutError):
            st.error("连接 SEC 超时或失败，请稍后重试。")
        except ValueError as error:
            st.error(str(error))
        else:
            st.subheader(report["公司"])
            st.write("报告类型：10-K 年报")
            st.write("财年结束日期：", report["财年结束日期"])
            st.write("提交日期：", report["提交日期"])
            st.link_button("打开 SEC 官方年报", report["链接"])
            show_financial_comparison(report, contact)