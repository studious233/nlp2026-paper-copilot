from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Iterable


COURSE_TOPICS = [
    {
        "id": "llm_agents_safety",
        "label": "大语言模型、智能体与安全",
        "course_anchor": "课件提到 ChatGPT/DeepSeek、预训练模型，以及 CCL 2026 的大语言模型与智能体、安全、对齐主题。",
        "keywords": [
            "large language model",
            "language model",
            "llm",
            "agent",
            "agents",
            "alignment",
            "safety",
            "jailbreak",
            "red teaming",
            "bias",
            "hallucination",
            "refusal",
            "unlearning",
            "steering",
            "preference",
            "reasoning model",
            "prompt",
        ],
    },
    {
        "id": "retrieval_qa",
        "label": "信息检索、RAG 与问答",
        "course_anchor": "课件第 28、36、47 页列出信息检索、问答系统、人机对话。",
        "keywords": [
            "retrieval",
            "retrieve",
            "retriever",
            "rag",
            "question answering",
            "qa",
            "reranking",
            "ranking",
            "search",
            "query",
            "evidence",
            "knowledge-intensive",
            "multi-hop",
            "passage",
        ],
    },
    {
        "id": "machine_translation_multilingual",
        "label": "机器翻译与多语种处理",
        "course_anchor": "课件第 28、31 页列出机器翻译，课程也强调不同语言差异。",
        "keywords": [
            "translation",
            "machine translation",
            "translate",
            "multilingual",
            "cross-lingual",
            "low-resource",
            "language transfer",
            "transliteration",
            "bilingual",
            "dialect",
            "minority language",
        ],
    },
    {
        "id": "summarization_generation",
        "label": "自动文摘与自然语言生成",
        "course_anchor": "课件第 28、45 页列出自动文摘，课程后续应用也包含文本摘要。",
        "keywords": [
            "summarization",
            "summary",
            "summarize",
            "generation",
            "generate",
            "caption",
            "captioning",
            "story",
            "writing",
            "narrative",
            "text generation",
        ],
    },
    {
        "id": "classification_social_sentiment",
        "label": "文本分类、情感与社会媒体计算",
        "course_anchor": "课件第 28、46 页列出文本分类、情感分析、社会媒体处理。",
        "keywords": [
            "classification",
            "categorization",
            "sentiment",
            "emotion",
            "toxicity",
            "hate speech",
            "stance",
            "social",
            "social media",
            "fact-checking",
            "misinformation",
            "detection",
            "detecting",
            "disinformation",
        ],
    },
    {
        "id": "information_extraction_kg",
        "label": "信息抽取、NER 与知识图谱",
        "course_anchor": "课件第 28 页列出信息抽取、知识表示，CCL 2026 主题包含知识图谱。",
        "keywords": [
            "information extraction",
            "extraction",
            "extract",
            "entity",
            "entities",
            "relation",
            "event extraction",
            "named entity",
            "ner",
            "knowledge graph",
            "ontology",
            "schema linking",
            "text-to-sql",
        ],
    },
    {
        "id": "linguistic_analysis",
        "label": "词法、句法、语义与语用分析",
        "course_anchor": "课件第 65、70-73、88 页强调语言层面、词法、句法、语义、语用和汉语难点。",
        "keywords": [
            "syntax",
            "syntactic",
            "semantic",
            "semantics",
            "pragmatic",
            "pragmatics",
            "word sense",
            "polysemy",
            "morphology",
            "parsing",
            "discourse",
            "acceptability",
            "lexical",
            "grammar",
            "ambiguity",
        ],
    },
    {
        "id": "speech_multimodal_ocr",
        "label": "语音、OCR 与多模态处理",
        "course_anchor": "课件第 28、49、50 页列出文字识别、语音技术、多模态信息处理。",
        "keywords": [
            "multimodal",
            "multi-modal",
            "vision-language",
            "vlm",
            "visual",
            "image",
            "video",
            "speech",
            "audio",
            "ocr",
            "document",
            "layout",
            "radiology",
        ],
    },
    {
        "id": "evaluation_efficiency",
        "label": "评测、鲁棒性与高效模型",
        "course_anchor": "课程 project 要求有测试语料、结果分析；近年 NLP 强调评测、效率、可信性。",
        "keywords": [
            "evaluation",
            "benchmark",
            "calibration",
            "robustness",
            "robust",
            "efficient",
            "efficiency",
            "pruning",
            "quantization",
            "uncertainty",
            "contamination",
            "confidence",
            "faithfulness",
            "interpretability",
            "explanation",
        ],
    },
    {
        "id": "chinese_information_processing",
        "label": "中文信息处理与中文计算",
        "course_anchor": "课件第 24、86-88 页强调中文信息处理、汉语无空格、形态少、语义灵活等特点。",
        "keywords": [
            "chinese",
            "chinese computing",
            "ccl",
            "nlpcc",
            "hanzi",
            "word segmentation",
            "segmentation",
            "中文",
            "汉语",
            "中文信息处理",
            "中国",
            "中文计算",
        ],
    },
]


TREND_DEFINITIONS = [
    ("RAG", ["rag", "retrieval-augmented", "retrieval augmented", "retrieval"]),
    ("智能体", ["agent", "agents", "web agents", "llm agents", "multi-agent"]),
    ("安全与对齐", ["safety", "jailbreak", "alignment", "bias", "refusal", "red teaming", "unlearning"]),
    ("多模态", ["multimodal", "multi-modal", "vision-language", "vlm", "image", "video", "audio", "speech"]),
    ("评测与基准", ["evaluation", "benchmark", "calibration", "contamination", "uncertainty"]),
    ("推理", ["reasoning", "chain-of-thought", "test-time", "logic", "mathematical"]),
    ("知识增强", ["knowledge graph", "knowledge", "schema", "ontology", "text-to-sql"]),
    ("高效模型", ["efficient", "pruning", "quantization", "sparse", "adapter", "compression"]),
    ("多语种", ["multilingual", "cross-lingual", "translation", "low-resource", "bilingual"]),
    ("医疗健康", ["medical", "clinical", "radiology", "health", "healthcare"]),
]


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "how",
    "in",
    "into",
    "is",
    "it",
    "its",
    "large",
    "language",
    "model",
    "models",
    "of",
    "on",
    "or",
    "the",
    "their",
    "through",
    "to",
    "towards",
    "using",
    "via",
    "with",
    "without",
    "we",
    "when",
    "what",
    "why",
    "your",
}


def normalize(text: str) -> str:
    text = text.replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", text.strip().lower())


def tokenize(text: str) -> list[str]:
    text = normalize(text)
    tokens = re.findall(r"[a-z][a-z0-9+\-']{1,}|[\u4e00-\u9fff]{2,}", text)
    return [t.strip("'") for t in tokens if t.strip("'") and t not in STOPWORDS]


def keyword_hits(text: str, keywords: Iterable[str]) -> int:
    low = normalize(text)
    score = 0
    for keyword in keywords:
        k = normalize(keyword)
        if not k:
            continue
        if re.search(r"[\u4e00-\u9fff]", k):
            score += low.count(k) * 2
        elif " " in k or "-" in k:
            score += low.count(k) * 3
        else:
            score += len(re.findall(rf"\b{re.escape(k)}s?\b", low))
    return score


def classify_record(record: dict) -> dict:
    text = " ".join(
        [
            record.get("title", ""),
            record.get("abstract", ""),
            record.get("venue", ""),
            record.get("track", ""),
        ]
    )
    scores = {}
    for topic in COURSE_TOPICS:
        score = keyword_hits(text, topic["keywords"])
        if score:
            scores[topic["id"]] = score
    if not scores:
        scores["linguistic_analysis"] = 1
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    record["topic_ids"] = [topic_id for topic_id, _ in ranked[:3]]
    record["primary_topic"] = ranked[0][0]
    record["topic_scores"] = scores
    record["trend_flags"] = detect_trends(text)
    return record


def detect_trends(text: str) -> list[str]:
    flags = []
    for label, keywords in TREND_DEFINITIONS:
        if keyword_hits(text, keywords):
            flags.append(label)
    return flags


def topic_lookup() -> dict[str, dict]:
    return {topic["id"]: topic for topic in COURSE_TOPICS}


def build_tfidf(records: list[dict]) -> tuple[list[dict], dict[str, list[str]]]:
    docs = [tokenize(record.get("title", "") + " " + record.get("abstract", "")) for record in records]
    df = Counter()
    for doc in docs:
        df.update(set(doc))
    total = max(len(docs), 1)
    topic_terms: dict[str, Counter] = defaultdict(Counter)
    for record, doc in zip(records, docs):
        tf = Counter(doc)
        weighted = {}
        for token, count in tf.items():
            idf = math.log((1 + total) / (1 + df[token])) + 1
            weighted[token] = count * idf
        top_terms = sorted(weighted.items(), key=lambda item: (-item[1], item[0]))[:8]
        record["top_terms"] = [term for term, _ in top_terms]
        for topic_id in record.get("topic_ids", []):
            topic_terms[topic_id].update(dict(top_terms[:5]))
    compact_topic_terms = {
        topic_id: [term for term, _ in counter.most_common(10)]
        for topic_id, counter in topic_terms.items()
    }
    return records, compact_topic_terms


def aggregate(records: list[dict]) -> dict:
    topic_counts = Counter(record["primary_topic"] for record in records)
    venue_counts = Counter(record.get("venue", "Unknown") for record in records)
    track_counts = Counter(record.get("track", "Unknown") for record in records)
    trend_counts = Counter()
    for record in records:
        trend_counts.update(record.get("trend_flags", []))
    return {
        "topic_counts": dict(topic_counts.most_common()),
        "venue_counts": dict(venue_counts.most_common()),
        "track_counts": dict(track_counts.most_common()),
        "trend_counts": dict(trend_counts.most_common()),
    }


def make_recommendations(records: list[dict], aggregates: dict) -> list[dict]:
    topic_counts = aggregates["topic_counts"]
    trend_counts = aggregates["trend_counts"]

    def topic_count(topic_id: str) -> int:
        return int(topic_counts.get(topic_id, 0))

    def trend_count(name: str) -> int:
        return int(trend_counts.get(name, 0))

    return [
        {
            "title": "RAG 语言变体鲁棒性评测平台",
            "fit": "贴合信息检索、问答系统、NLP 难点中的歧义和非规范表达。",
            "why_now": f"当前样本中 RAG/检索相关记录约 {trend_count('RAG')} 条，EACL 2026 已有 RAG 脆弱性和表格文本 RAG 论文。",
            "difficulty": "中等",
            "deliverable": "构造 30-50 个查询扰动样例，比较 BM25、TF-IDF、向量检索、重排前后的 Recall@5/MRR。",
        },
        {
            "title": "中文网络新词与歧义识别小系统",
            "fit": "直接对应课件中的新词、非规范表达、中文语义灵活和自然语言歧义。",
            "why_now": "CCL 2026 征稿主题包含中文信息处理、词法句法语义结构、大语言模型安全与应用。",
            "difficulty": "中等偏低",
            "deliverable": "收集中文网络句子，做新词发现、歧义类型标注、规则+统计分类和错误分析。",
        },
        {
            "title": "LLM 安全回答一致性检测器",
            "fit": "对应问答系统、人机对话、模型评测和安全对齐。",
            "why_now": f"安全与对齐相关趋势约 {trend_count('安全与对齐')} 条，是 2026 公开论文和会议主题中的高频方向。",
            "difficulty": "中等",
            "deliverable": "设计提示扰动集，统计同义改写下回答拒答、幻觉、立场变化，并输出可解释报告。",
        },
        {
            "title": "课程论文热点雷达与选题推荐系统",
            "fit": "正好回答课件最后的思考作业：从顶会录用论文题名中寻找热点。",
            "why_now": f"当前已分析 {len(records)} 条公开论文/会议主题记录，可持续更新 ACL 2026、EMNLP 2026 数据。",
            "difficulty": "中等",
            "deliverable": "完成数据采集、课程主题分类、趋势可视化、论文检索和项目选题推荐。",
        },
        {
            "title": "多模态文档信息抽取演示系统",
            "fit": "对应文字识别、信息抽取、知识图谱和多模态处理。",
            "why_now": f"多模态相关记录约 {trend_count('多模态')} 条，EACL 2026 已出现文档导航、OCR 替代、医学图文等方向。",
            "difficulty": "偏高",
            "deliverable": "用公开票据/论文首页图片做 OCR 或版面解析，抽取实体字段并评估准确率。",
        },
        {
            "title": "轻量级文本分类与可解释关键词分析器",
            "fit": "贴合文本分类、情感分析、信息过滤和课程基础方法。",
            "why_now": f"分类/社会媒体方向约 {topic_count('classification_social_sentiment')} 条，适合做清晰实验。",
            "difficulty": "中等偏低",
            "deliverable": "对新闻/评论数据做 TF-IDF、朴素贝叶斯/SVM 分类，输出关键词解释和混淆矩阵。",
        },
    ]
