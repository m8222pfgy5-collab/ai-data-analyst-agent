# AI Data Analyst Agent

一个用 Streamlit 和 pandas 制作的销售数据分析工具。上传 CSV 后，可以预览订单、查看销售额统计和分类柱状图，也可以用 OpenAI 生成中文分析报告。

## 在 Windows 上运行

在项目文件夹里打开 PowerShell，安装依赖并启动：

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

打开终端显示的网页地址，上传 `sample_sales.csv`。样例的已知销售额合计为 425.00，其中有 1 笔订单的销售额缺失。

## 生成 AI 报告

准备自己的 [OpenAI API 密钥](https://platform.openai.com/api-keys)。如果 Streamlit 正在运行，先按 `Ctrl + C`，然后在同一个 PowerShell 终端运行：

```powershell
Read-Host "请去网页复制 API 密钥，回来后只按 Enter" | Out-Null
$env:OPENAI_API_KEY = ([string](Get-Clipboard -Raw)).Trim()
.\.venv\Scripts\python.exe -m streamlit run app.py
```

看到提示后，去网页复制密钥，回终端只按 Enter，再继续运行后面的命令。上传样例后点击「生成 AI 报告」。报告会根据汇总数据生成，样例中的 Sports 类别有 1 笔订单缺少销售额。

## CSV 格式

CSV 至少需要 `category`（类别）和 `revenue`（销售额）两列。空文件或缺少必要列时，网页会显示相应提示。

## V2 新功能

- 按商品类别筛选订单，并将筛选后的完整结果下载为 CSV。
- 用自然语言查询销售额排名、分类汇总、平均单笔销售额和缺失金额。应用会展示实际执行的 SQLite 查询和结果。
- 用中文或英文询问销售指标。RAG 通过语义检索查找本地指标说明，并提供可查看的参考原文。

### 试用示例

1. 上传 `sample_sales.csv`，选择 Electronics。销售额应显示为 245，下载的 CSV 应包含订单 1001 和 1003。
2. 切回「全部类别」，在 SQL 问答里输入「平均一单卖多少钱？」。预期结果为 141.67。
3. 在 RAG 问答里输入「没有记录的款项该怎么处理？」。答案应说明金额按未知处理。