from __future__ import annotations

import csv
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from analyzer import COURSE_TOPICS, aggregate, build_tfidf, classify_record, make_recommendations, topic_lookup


ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
PDF_PATH = ROOT / "data" / "source" / "L01-intro.pdf"


EACL_SOURCES = [
    {
        "venue": "EACL 2026",
        "track": "Main Conference",
        "url": "https://2026.eacl.org/program/main-accepted/",
        "record_type": "paper",
        "status": "public",
    },
    {
        "venue": "EACL 2026",
        "track": "Findings",
        "url": "https://2026.eacl.org/program/findings-accepted/",
        "record_type": "paper",
        "status": "public",
    },
    {
        "venue": "EACL 2026",
        "track": "Industry Track",
        "url": "https://2026.eacl.org/program/industry-accepted/",
        "record_type": "paper",
        "status": "public",
    },
    {
        "venue": "EACL 2026",
        "track": "Student Research Workshop",
        "url": "https://2026.eacl.org/program/srw-accepted/",
        "record_type": "paper",
        "status": "public",
    },
]


CONFERENCE_STATUS = [
    {
        "name": "EACL 2026",
        "status": "已公开录用论文",
        "date": "2026-03-24 至 2026-03-29",
        "use_in_project": "作为当前公开论文样本主干，用于热点分类、关键词抽取和检索。",
        "source": "https://2026.eacl.org/program/main-accepted/",
    },
    {
        "name": "ACL 2026",
        "status": "会议将于 2026-07-02 至 2026-07-07 举行，录用通知已在 2026-04-04 发出，但 accepted papers 页面截至 2026-06-08 仍显示 Coming soon。",
        "date": "2026-07-02 至 2026-07-07",
        "use_in_project": "在界面中标为待公开数据源，保留后续更新入口。",
        "source": "https://2026.aclweb.org/",
    },
    {
        "name": "EMNLP 2026",
        "status": "仍处于投稿与评审流程，官方通知日期为 2026-08-20。",
        "date": "2026-10-24 至 2026-10-29",
        "use_in_project": "只用于时间线和数据源状态，不把尚未公布的录用论文硬写入分析。",
        "source": "https://2026.emnlp.org/calls/main_conference_papers/",
    },
    {
        "name": "CCL 2026",
        "status": "征稿阶段。会议将于 2026-10-15 至 2026-10-18 在湖北宜昌举行。",
        "date": "2026-10-15 至 2026-10-18",
        "use_in_project": "抽取官方征稿主题，作为中文 NLP 与课程主题对齐依据。",
        "source": "https://cips-cl.org/?p=88858",
    },
    {
        "name": "NLPCC 2026",
        "status": "征稿与共享任务阶段。会议将于 2026-11-03 至 2026-11-05 在澳门举行。",
        "date": "2026-11-03 至 2026-11-05",
        "use_in_project": "抽取共享任务和中文计算方向，补充国内应用型任务视角。",
        "source": "https://tcci.ccf.org.cn/conference/2026/",
    },
]


CCL_TOPICS = [
    "语言资源和评测",
    "语义学和词汇本体论",
    "语言结构分析、语用学",
    "信息检索、信息抽取与知识图谱",
    "机器翻译和多语言/资源缺乏语言信息处理",
    "问答系统、人机对话系统",
    "社会计算、社交媒体计算、情感计算",
    "语音与多模态信息处理",
    "大语言模型与智能体",
    "大语言模型安全、价值观与对齐",
    "自然语言处理应用",
]


NLPCC_TASK_SEEDS = [
    "Scientific Research Agent shared task",
    "Chinese text error correction and evaluation",
    "Multimodal, multilingual and multi-hop medical instructional video question answering",
    "Gender bias detection, classification and mitigation in Chinese texts",
    "Natural language processing and Chinese computing shared task",
]


FALLBACK_PAPERS = [
    {
        "title": "GRITHopper: Decomposition-Free Multi-Hop Dense Retrieval",
        "authors": "Justus-Jonas Erker; Nils Reimers; Iryna Gurevych",
        "venue": "EACL 2026",
        "track": "Main Conference",
        "record_type": "paper",
        "source_url": "https://2026.eacl.org/program/main-accepted/",
    },
    {
        "title": "Out of Style: RAG's Fragility to Linguistic Variation",
        "authors": "Tianyu Cao; Neel Bhandari; Akhila Yerukola; Akari Asai; Maarten Sap",
        "venue": "EACL 2026",
        "track": "Main Conference",
        "record_type": "paper",
        "source_url": "https://2026.eacl.org/program/main-accepted/",
    },
    {
        "title": "Teams of LLM Agents can Exploit Zero-Day Vulnerabilities",
        "authors": "Yuxuan Zhu; Antony Kellermann; Akul Gupta; Philip Li; Richard Fang; Rohan Bindu; Daniel Kang",
        "venue": "EACL 2026",
        "track": "Main Conference",
        "record_type": "paper",
        "source_url": "https://2026.eacl.org/program/main-accepted/",
    },
    {
        "title": "Multilingual Retrieval-Augmented Generation for Knowledge-Intensive Question Answering Task",
        "authors": "Leonardo Ranaldi",
        "venue": "EACL 2026",
        "track": "Findings",
        "record_type": "paper",
        "source_url": "https://2026.eacl.org/program/findings-accepted/",
    },
]


def fetch_url(url: str) -> str:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=30) as response:
        return response.read().decode("utf-8", "replace")


def strip_tags(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_papers_from_html(page_html: str, source: dict) -> list[dict]:
    patterns = [
        re.compile(
        r'<span class="paper-title">(.*?)</span>\s*<span class="paper-authors">(.*?)</span>',
        re.S,
        ),
        re.compile(
            r"<(?:p|li)[^>]*>\s*<strong>(.*?)</strong>\s*<br\s*/?>\s*<em>(.*?)</em>\s*</(?:p|li)>",
            re.S,
        ),
    ]
    papers = []
    seen = set()
    for pattern in patterns:
        for match in pattern.finditer(page_html):
            title = strip_tags(match.group(1))
            authors = strip_tags(match.group(2))
            if not title or not authors or title in seen:
                continue
            seen.add(title)
            papers.append(
                {
                    "id": f"{source['venue'].lower().replace(' ', '-')}-{source['track'].lower().replace(' ', '-')}-{len(papers) + 1:04d}",
                    "title": title,
                    "authors": authors,
                    "venue": source["venue"],
                    "track": source["track"],
                    "year": 2026,
                    "record_type": source["record_type"],
                    "source_url": source["url"],
                }
            )
    return papers


def collect_eacl_papers() -> tuple[list[dict], list[dict]]:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    records = []
    manifest = []
    for source in EACL_SOURCES:
        item = dict(source)
        try:
            page_html = fetch_url(source["url"])
            raw_path = DATA_RAW / f"{source['venue'].replace(' ', '_')}_{source['track'].replace(' ', '_')}.html"
            raw_path.write_text(page_html, encoding="utf-8")
            parsed = parse_papers_from_html(page_html, source)
            records.extend(parsed)
            item["fetched"] = True
            item["records"] = len(parsed)
            item["raw_file"] = raw_path.name
        except (OSError, URLError) as exc:
            item["fetched"] = False
            item["records"] = 0
            item["error"] = str(exc)
        manifest.append(item)
    if not records:
        records = [dict(item, id=f"fallback-{i:03d}", year=2026) for i, item in enumerate(FALLBACK_PAPERS, 1)]
    return records, manifest


def collect_call_topics() -> list[dict]:
    records = []
    for i, title in enumerate(CCL_TOPICS, start=1):
        records.append(
            {
                "id": f"ccl-2026-topic-{i:02d}",
                "title": f"CCL 2026 征稿主题：{title}",
                "authors": "中国中文信息学会计算语言学专业委员会",
                "venue": "CCL 2026",
                "track": "Call Topic",
                "year": 2026,
                "record_type": "call_topic",
                "source_url": "https://cips-cl.org/?p=88858",
            }
        )
    for i, title in enumerate(NLPCC_TASK_SEEDS, start=1):
        records.append(
            {
                "id": f"nlpcc-2026-task-{i:02d}",
                "title": f"NLPCC 2026 共享任务：{title}",
                "authors": "CCF-NLP / NLPCC 2026",
                "venue": "NLPCC 2026",
                "track": "Shared Task",
                "year": 2026,
                "record_type": "shared_task",
                "source_url": "https://tcci.ccf.org.cn/conference/2026/shared-tasks/",
            }
        )
    return records


def extract_course_profile() -> dict:
    anchors = [
        {
            "page": 28,
            "title": "NLP 研究内容",
            "notes": "机器翻译、信息检索、自动文摘、文本分类、问答系统、信息抽取、情感分析、语音、OCR、多模态等。",
        },
        {
            "page": 75,
            "title": "NLP 处理难点",
            "notes": "抽象性、组合性、歧义性、进化性、非规范性、主观性、知识性、难移植性。",
        },
        {
            "page": 88,
            "title": "现代汉语特定难度",
            "notes": "汉语缺乏狭义形态，语法和语义灵活，词义、句义、语境理解困难。",
        },
        {
            "page": 93,
            "title": "基本方法",
            "notes": "基于规则、统计方法、错误驱动学习、神经网络学习，以及理性主义与经验主义结合。",
        },
        {
            "page": 119,
            "title": "思考作业",
            "notes": "选取顶会，从录用论文名中找热点，如文本分类、情感分析、NER、预训练模型占比等。",
        },
    ]
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(PDF_PATH))
        page_count = len(reader.pages)
    except Exception:
        page_count = None
    return {
        "course": "自然语言处理技术",
        "source_pdf": str(PDF_PATH.name),
        "page_count": page_count,
        "anchors": anchors,
        "topic_taxonomy": COURSE_TOPICS,
    }


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def build() -> dict:
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    paper_records, manifest = collect_eacl_papers()
    records = paper_records + collect_call_topics()
    analyzed = [classify_record(record) for record in records]
    analyzed, topic_terms = build_tfidf(analyzed)
    aggregates = aggregate(analyzed)
    topics = topic_lookup()
    recommendations = make_recommendations(analyzed, aggregates)
    course_profile = extract_course_profile()
    built_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    dashboard = {
        "metadata": {
            "project": "NLP 2026 Research Radar",
            "title": "NLP 2026 研究热点雷达与课程选题助手",
            "built_at": built_at,
            "records": len(analyzed),
            "paper_records": sum(1 for record in analyzed if record["record_type"] == "paper"),
            "note": "截至 2026-06-08，ACL 2026 与 EMNLP 2026 论文完整列表尚未公开，本项目只分析已公开资料并保留后续更新入口。",
        },
        "conference_status": CONFERENCE_STATUS,
        "course_profile": course_profile,
        "topics": topics,
        "topic_terms": topic_terms,
        "aggregates": aggregates,
        "records": analyzed,
        "recommendations": recommendations,
        "source_manifest": manifest,
    }

    write_json(DATA_PROCESSED / "dashboard.json", dashboard)
    write_json(DATA_PROCESSED / "records.json", analyzed)
    write_json(DATA_PROCESSED / "course_profile.json", course_profile)
    write_json(DATA_PROCESSED / "source_manifest.json", manifest)
    write_csv(
        DATA_PROCESSED / "records.csv",
        analyzed,
        [
            "id",
            "title",
            "authors",
            "venue",
            "track",
            "year",
            "record_type",
            "primary_topic",
            "topic_ids",
            "trend_flags",
            "top_terms",
            "source_url",
        ],
    )
    hotspot_rows = []
    for topic_id, count in aggregates["topic_counts"].items():
        topic = topics.get(topic_id, {})
        hotspot_rows.append(
            {
                "topic_id": topic_id,
                "topic": topic.get("label", topic_id),
                "count": count,
                "top_terms": ", ".join(topic_terms.get(topic_id, [])),
                "course_anchor": topic.get("course_anchor", ""),
            }
        )
    write_csv(DATA_PROCESSED / "hotspots.csv", hotspot_rows, ["topic_id", "topic", "count", "top_terms", "course_anchor"])
    return dashboard


if __name__ == "__main__":
    result = build()
    json.dump(result["metadata"], sys.stdout, ensure_ascii=False, indent=2)
    print()
