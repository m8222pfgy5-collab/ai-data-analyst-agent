import json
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
    ticker = ticker.strip().upper()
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
    accession = recent["accessionNumber"][latest]
    archive_folder = accession.replace("-", "")
    document = recent["primaryDocument"][latest]

    return {
        "公司": company_data["name"],
        "CIK": cik,
        "提交编号": accession,
        "财年结束日期": recent["reportDate"][latest],
        "提交日期": recent["filingDate"][latest],
        "链接": (
            f"https://www.sec.gov/Archives/edgar/data/"
            f"{cik}/{archive_folder}/{document}"
        ),
    }