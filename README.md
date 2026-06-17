# NLP 2026 Research Radar

课程项目原型：NLP 2026 论文知识库问答系统。

当前阶段只交付可运行项目和演示界面，不生成报告、PPT、演示视频。

## 项目定位

本项目整理 2026 年当前公开的 NLP 会议资料，构建一个带证据引用的论文知识库问答系统。当前界面保留总览与热点分析，同时新增 Paper Copilot 问答页：

- 2026 已公开论文/会议主题采集
- 论文主题分类
- 热点关键词抽取
- 论文与共享任务证据检索
- 基于 DeepSeek API 的知识库问答
- 回答引用对应论文证据
- 数据源公开状态说明

截至 2026-06-08，ACL 2026 与 EMNLP 2026 的完整录用论文列表尚未正式公开，因此系统不会硬写入尚未公布的论文数据。当前论文样本以 EACL 2026 已公开录用论文为主，并补充 CCL 2026、NLPCC 2026 的官方主题和共享任务信息。

## 运行

```powershell
python .\src\build_dataset.py
python .\src\app.py --port 8010
```

然后打开：

```text
http://127.0.0.1:8010
```

## DeepSeek API

项目会优先读取环境变量或本地 `.env` 文件：

```text
DEEPSEEK_API_KEY=你的 DeepSeek API Key
DEEPSEEK_MODEL=deepseek-v4-flash
```

未配置 API key 时，问答页仍会使用本地论文检索结果生成备用回答；配置后会走 DeepSeek `/chat/completions` 接口，并把检索到的论文证据一并传入模型。

## 主要文件

- `src/build_dataset.py`：抓取官方页面并生成分析数据
- `src/analyzer.py`：课程主题分类、关键词抽取、趋势统计
- `src/app.py`：本地演示服务、知识库检索与 DeepSeek 问答接口
- `web/index.html`：项目演示界面
- `data/processed/dashboard.json`：前端使用的完整数据
- `data/processed/records.csv`：论文与主题记录
- `data/processed/hotspots.csv`：热点统计

## 数据来源

- EACL 2026 accepted papers
- ACL 2026 official website
- EMNLP 2026 official call
- CCL 2026 official call
- NLPCC 2026 official conference/shared task pages

说明：课程 PDF 只作为本地理解课程背景的参考资料，不随公开仓库发布。
