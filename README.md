# AI Data Analyst Agent

**V3** · [English](#english) · [中文说明](#chinese)

<a id="english"></a>

A bilingual Streamlit dashboard for investigating sales changes. Start with a CSV, trace a monthly change back to product categories, and compare growth with a public company over matching fiscal years.

![Overview with 7 sample orders, 940.00 in recorded sales and a category breakdown](screenshots/overview-en.png)

## Try the built-in example

Run the app using the [setup instructions](#setup). Select **English** in the sidebar, check **Use sample data**, and leave **All categories** selected. The demo runs without an API key.

| View | What to check |
| --- | --- |
| Overview | 7 orders, 940.00 in recorded sales, 1 missing amount |
| Monthly trends → February 2026 | Sales rose from 300.00 to 360.00, up 20.0% |
| Monthly trends → March 2026 | Recorded sales fell from 360.00 to 280.00, down 22.2% |
| Orders | Order 1007 is a Sports order with no recorded amount |

<details>
<summary>See how Electronics and Home contributed to February’s 20% growth</summary>

Electronics gained 80.00 while Home fell by 20.00. The net increase was 60.00.

![February 2026 sales and changes by category](screenshots/monthly-trends-en.png)

</details>

**March needs a closer look.** Electronics fell by 100.00 and Home gained 20.00. Together they account for the 80.00 drop in **recorded** sales. The missing Sports amount means the actual change is still uncertain. If the trend table displays zero for Sports, check order 1007 before drawing conclusions.

## Explore your own data

Upload a UTF-8 CSV with one row per order. Keep the column names in English in both interface languages.

| Column | Requirement | Example |
| --- | --- | --- |
| `category` | Required for grouping | Electronics |
| `revenue` | Required column. Missing or invalid amounts are flagged and excluded from totals and averages. | 120.50 |
| `order_date` | Needed for trends and fiscal-year comparisons | 2026-03-03 |
| `order_id` | Optional identifier for checking individual orders | 1007 |

- **Orders and reports** — Filter by category, export the filtered CSV, or review totals and missing amounts in **Sales report**.
- **Ask your data** — Try “Which two categories had the highest recorded sales?” The model selects a supported query type. The app runs a predefined SQL query in memory with SQLite. Open **View SQL and parameters** to check the calculation. Supported questions cover category totals, rankings, missing amounts, and average order value overall or by category.
- **Metric guide** — Ask “Why are missing amounts excluded from average order value?” The app retrieves relevant metric definitions before generating an answer.
- **SEC filings and peer comparison** — Enter a ticker or review AI suggestions. The app uses the full CSV for comparisons, aligns orders with two consecutive fiscal years from the peer’s filing, and breaks down your sales change into order volume and average order value.

Only confirm a comparison if your file covers both full periods on a consistent basis. The three-month demo is too short. Both periods need complete amounts and both prior-year totals must be positive to calculate a growth gap in percentage points.

<a id="setup"></a>

## Run locally · 本地运行

**Windows PowerShell** · Python 3.12 recommended / 建议使用 Python 3.12

For a fresh copy, clone the repository. If you already have the project, open its folder and skip the first two commands.  
首次下载可运行以下两条命令。已有项目时，直接在项目根目录打开终端，跳过这两条。

```powershell
git clone https://github.com/m8222pfgy5-collab/ai-data-analyst-agent.git
cd ai-data-analyst-agent
```

Create the virtual environment once, install dependencies, and launch the app. If `.venv` already exists, skip the first line.  
创建虚拟环境、安装依赖并启动应用。已有 `.venv` 时跳过第一行。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the Local URL shown in the terminal. Press **Ctrl+C** to stop the app.  
打开终端显示的 Local URL。按 **Ctrl+C** 停止运行。

### Optional connections · 可选配置

| Feature / 功能 | Environment variable / 环境变量 |
| --- | --- |
| Dashboard, trends, CSV export, basic summary / 概览、趋势、导出、基础摘要 | None / 无需配置 |
| Sales questions, metric explanations, AI reports / 销售问答、指标问答、AI 报告 | `OPENAI_API_KEY` |
| SEC filings, manual ticker comparison / 公司财报、手动输入股票代码对比 | `SEC_CONTACT_EMAIL` |
| AI peer matching with SEC checks / 智能推荐同行并核对 SEC 数据 | Both / 两者都需要 |

Stop the app first. Run only the lines you need in the same PowerShell window, then restart.  
先停止应用，在同一 PowerShell 窗口按需设置环境变量，再运行最后一行重启。输入密钥时，终端会隐藏输入内容。

```powershell
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "OpenAI API key" -AsSecureString)).Password
$env:SEC_CONTACT_EMAIL = Read-Host "Contact email for SEC requests"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

AI features may send questions, retrieved definitions, sales summaries, or a business profile to OpenAI. Review the profile before requesting matches. SEC requests use your contact email. Keep credentials out of Git and use data you have permission to share.

AI 功能可能将问题、检索到的指标说明、销售汇总或业务摘要发给 OpenAI。推荐同行前可先预览摘要。SEC 请求会使用你的联系邮箱。请勿将密钥提交到 Git，分析前请确认数据可以共享。

---

<a id="chinese"></a>

## 中文说明

这个中英文销售分析工具可以帮你回答三个问题。销售额变了多少？哪些品类贡献了变化？按同行的财年重新统计后，双方的增速相差多少？

![示例数据的销售概览，展示 7 笔订单、940.00 的已知销售额和品类分布](screenshots/overview-zh.png)

### 用示例订单验证结果

按照[本地运行](#setup)启动应用，在侧栏勾选 **使用示例数据**，保留 **全部类别**。这部分无需 API 密钥。

| 页面 | 预期结果 |
| --- | --- |
| 销售概览 | 共 7 笔订单，已知销售额 940.00，其中 1 笔金额缺失 |
| 月度趋势 → 2026-02 | 销售额从 300.00 增至 360.00，环比上升 20.0% |
| 月度趋势 → 2026-03 | 已知销售额从 360.00 降至 280.00，环比下降 22.2% |
| 订单明细 | 编号为 1007 的 Sports 订单缺少金额 |

<details>
<summary>展开查看 2 月销售额增长 20% 的品类明细</summary>

Electronics 增加 80.00，Home 减少 20.00，合计增加 60.00。

![2026 年 2 月销售额与各品类环比变化](screenshots/monthly-trends-zh.png)

</details>

**3 月的数据要多看一眼。** Electronics 减少了 100.00，Home 增加了 20.00，合计减少 80.00。由于 Sports 还有一笔金额未知，仅凭现有记录无法确定实际销售额的变化幅度。即使趋势表把 Sports 显示为 0，也请回到订单明细核对第 1007 号订单。

### 换成自己的 CSV

使用 UTF-8 编码，每行代表一笔订单。中文界面也使用英文列名。

| 列名 | 用途 | 示例 |
| --- | --- | --- |
| `category` | 必需，按商品类别分组 | Electronics |
| `revenue` | 必需，缺失或无效的金额会单独标记，计算总额和均值时跳过 | 120.50 |
| `order_date` | 月度趋势和同行增速对比需要订单日期 | 2026-03-03 |
| `order_id` | 可选，方便核对单笔订单 | 1007 |

### 从订单明细到同行对比

- **订单明细与销售报告** — 在侧栏筛选类别，导出筛选后的 CSV，或查看销售汇总与缺失金额笔数。
- **销售问答** — 试试“已知销售额最高的两个品类是什么？”模型识别问题类型，程序在本地内存中用 SQLite 执行预设查询。展开 **查看 SQL 和参数** 可以核对计算过程。支持品类汇总、排名、缺失金额统计、整体或分品类的平均每单金额。
- **指标问答** — 试试“为什么平均每单金额要跳过空值？”程序先检索相关指标定义，再结合资料生成解释。
- **公司财报与同行对比** — 手动输入股票代码，或查看 AI 推荐的候选公司。同行对比使用完整销售表，按对方年报的两个连续财年汇总订单，再将销售额变化拆分为订单量和平均每单金额两部分。

内置示例只有三个月，不能用来确认两个完整财年的增速。请先核对两个财年的日期范围、币种和统计口径。两期都要有订单且金额完整，双方上个财年的金额也都需要大于零，才能计算增速差。结果以百分点表示。
