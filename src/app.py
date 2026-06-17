from __future__ import annotations

import argparse
import json
import os
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = ROOT / "web"
DATA_ROOT = ROOT / "data" / "processed"
APP_ROUTES = {"/", "/hotspots", "/knowledge", "/chat", "/search", "/recommend", "/sources"}
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"

QUERY_EXPANSIONS = {
    "情感分析": ["sentiment", "emotion", "affective", "情感计算", "social"],
    "情感": ["sentiment", "emotion", "affective", "情感计算"],
    "中文": ["chinese", "hanzi", "中文", "汉语", "中文计算", "chinese computing"],
    "问答": ["question answering", "qa", "dialogue", "对话"],
    "机器翻译": ["machine translation", "translation", "multilingual", "cross-lingual"],
    "信息抽取": ["information extraction", "entity", "relation", "event extraction"],
    "知识图谱": ["knowledge graph", "ontology", "schema"],
    "文本分类": ["classification", "categorization", "detection"],
    "自动文摘": ["summarization", "summary"],
    "大模型": ["large language model", "llm", "language model"],
    "智能体": ["agent", "agents"],
    "安全": ["safety", "jailbreak", "alignment", "bias", "refusal"],
    "多模态": ["multimodal", "vision-language", "vlm", "image", "video", "audio"],
    "语音": ["speech", "audio"],
}


def load_dashboard() -> dict:
    path = DATA_ROOT / "dashboard.json"
    if not path.exists():
        raise FileNotFoundError("dashboard.json not found. Run: python src/build_dataset.py")
    return json.loads(path.read_text(encoding="utf-8"))


def read_local_env() -> dict:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return {}
    values = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if not item or item.startswith("#") or "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def config_value(name: str, default: str = "") -> str:
    return os.getenv(name) or read_local_env().get(name, default)


def clean_title(title: str) -> str:
    text = str(title or "")
    text = re.sub(r"\$\\texttt\{([^}]+)\}\$", r"\1", text)
    text = re.sub(r"\\texttt\{([^}]+)\}", r"\1", text)
    text = text.replace(r"$\infty$", "Infinity").replace(r"\infty", "Infinity")
    text = re.sub(r"\$([A-Za-z0-9]+)\^(\d+)\$", r"\1\2", text)
    text = re.sub(r"\$([A-Za-z0-9]+)\$", r"\1", text)
    return " ".join(text.replace("$", "").split())


def topic_label(dashboard: dict, topic_id: str) -> str:
    topic = dashboard.get("topics", {}).get(topic_id, {})
    return topic.get("label") or topic_id


def record_text(record: dict, dashboard: dict) -> str:
    topic_labels = [topic_label(dashboard, item) for item in record.get("topic_ids", [])]
    return " ".join(
        [
            record.get("title", ""),
            record.get("authors", ""),
            record.get("venue", ""),
            record.get("track", ""),
            record.get("record_type", ""),
            " ".join(topic_labels),
            " ".join(record.get("top_terms", [])),
            " ".join(record.get("trend_flags", [])),
        ]
    ).lower()


def score_record(record: dict, query: str) -> int:
    dashboard = load_dashboard()
    return score_record_with_dashboard(record, query, dashboard)


def score_record_with_dashboard(record: dict, query: str, dashboard: dict) -> int:
    if not query:
        return 1
    fields = record_text(record, dashboard)
    parts = [part.lower() for part in query.split() if part.strip()]
    for key, expansions in QUERY_EXPANSIONS.items():
        if key.lower() in query.lower():
            parts.extend(item.lower() for item in expansions)
    return sum(fields.count(part) for part in parts)


def search_records(dashboard: dict, query: str, topic: str = "", record_type: str = "", limit: int = 120) -> list[dict]:
    rows = []
    for record in dashboard["records"]:
        if topic and topic not in record.get("topic_ids", []):
            continue
        if record_type and record_type != record.get("record_type"):
            continue
        score = score_record_with_dashboard(record, query, dashboard)
        if query and score <= 0:
            continue
        row = dict(record)
        row["title"] = clean_title(row.get("title", ""))
        row["search_score"] = score
        rows.append(row)
    type_priority = {"paper": 0, "shared_task": 1, "call_topic": 2}
    rows.sort(
        key=lambda item: (
            -item["search_score"],
            type_priority.get(item.get("record_type"), 9),
            item.get("venue", ""),
            item.get("title", ""),
        )
    )
    return rows[:limit]


def evidence_from_record(record: dict, dashboard: dict, index: int) -> dict:
    topic_labels = [topic_label(dashboard, topic_id) for topic_id in record.get("topic_ids", [])]
    return {
        "ref": f"E{index}",
        "id": record.get("id", ""),
        "title": clean_title(record.get("title", "")),
        "authors": record.get("authors", "") or "未提供",
        "venue": record.get("venue", ""),
        "track": record.get("track", ""),
        "record_type": record.get("record_type", ""),
        "topic_labels": topic_labels,
        "top_terms": record.get("top_terms", [])[:8],
        "trend_flags": record.get("trend_flags", []),
        "source_url": record.get("source_url", ""),
        "score": record.get("search_score", 0),
    }


def local_answer(question: str, evidence: list[dict], reason: str = "") -> str:
    if not evidence:
        return "我在当前论文知识库里没有找到足够相关的证据。可以换成更具体的关键词，例如 RAG、agent、multimodal、中文、evaluation。"
    top = evidence[:3]
    lines = [
        f"我先根据当前论文知识库检索到 {len(evidence)} 条相关证据。这个问题可以从以下方向回答：",
        "",
    ]
    for item in top:
        topics = "、".join(item["topic_labels"][:2]) or "未归类主题"
        terms = "、".join(item["top_terms"][:4]) or "暂无关键词"
        lines.append(f"- [{item['ref']}] {item['title']}：属于 {topics}，关键词包括 {terms}。")
    lines.extend(
        [
            "",
            "综合这些证据，可以把回答组织成“研究方向是什么、代表论文有哪些、适合怎样继续做实验”三部分。",
        ]
    )
    if reason:
        lines.append(f"\n当前未调用 DeepSeek：{reason}")
    return "\n".join(lines)


def normalize_answer(text: str) -> str:
    lines = []
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue
        if re.match(r"^(好的|没问题|你好|您好)[，,！!。.\s]*(同学)?", line):
            continue
        line = line.replace("同学！", "").replace("同学，", "")
        line = line.replace("根据你提供的", "根据当前知识库证据中的")
        line = line.replace("我来为你梳理一下", "可以梳理为")
        lines.append(line)
    return "\n".join(lines).strip()


def build_deepseek_messages(question: str, evidence: list[dict], history: list[dict]) -> list[dict]:
    evidence_text = "\n\n".join(
        [
            (
                f"[{item['ref']}]\n"
                f"标题：{item['title']}\n"
                f"作者/来源：{item['authors']}\n"
                f"会议：{item['venue']} · {item['track']}\n"
                f"主题：{'、'.join(item['topic_labels'])}\n"
                f"关键词：{'、'.join(item['top_terms'])}\n"
                f"链接：{item['source_url']}"
            )
            for item in evidence
        ]
    )
    trimmed_history = [
        {"role": msg.get("role"), "content": str(msg.get("content", ""))[:800]}
        for msg in history[-6:]
        if msg.get("role") in {"user", "assistant"} and msg.get("content")
    ]
    system = (
        "你是 NLP 2026 Paper Copilot，一个面向研究生课程项目的论文知识库问答助手。"
        "你只能依据用户给定的论文证据回答，不要编造不存在的论文、作者、实验或结论。"
        "回答要用中文，结构清楚，适合课堂展示。"
        "凡是用到证据，必须标注 [E1]、[E2] 这样的引用。"
        "如果证据不足，直接说明不足，并给出下一步检索建议。"
        "不要寒暄，不要说“好的”“没问题”“你好”，不要使用夸张宣传语。"
        "回答控制在 4 到 6 个要点内，优先写具体论文、方向和可继续实验的依据。"
    )
    user = f"用户问题：{question}\n\n当前检索证据：\n{evidence_text}"
    return [{"role": "system", "content": system}, *trimmed_history, {"role": "user", "content": user}]


def call_deepseek(question: str, evidence: list[dict], history: list[dict]) -> tuple[str, str]:
    api_key = config_value("DEEPSEEK_API_KEY")
    if not api_key:
        return "", "未配置 DEEPSEEK_API_KEY"
    model = config_value("DEEPSEEK_MODEL", "deepseek-v4-flash")
    base_url = config_value("DEEPSEEK_API_URL", DEEPSEEK_URL)
    payload = {
        "model": model,
        "messages": build_deepseek_messages(question, evidence, history),
        "thinking": {"type": "disabled"},
        "temperature": 0.2,
        "max_tokens": 900,
        "stream": False,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urlrequest.Request(
        base_url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urlrequest.urlopen(request, timeout=45) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urlerror.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:500]
        return "", f"DeepSeek HTTP {exc.code}: {detail}"
    except Exception as exc:  # noqa: BLE001 - surfaced to local demo UI.
        return "", f"DeepSeek 请求失败：{exc}"
    choices = body.get("choices") or []
    if not choices:
        return "", "DeepSeek 返回为空"
    message = choices[0].get("message", {})
    return normalize_answer(message.get("content") or ""), ""


class RadarHandler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def translate_path(self, path: str) -> str:
        parsed = urlparse(path)
        clean = parsed.path
        if clean in APP_ROUTES:
            clean = "/index.html"
        return str(WEB_ROOT / clean.lstrip("/"))

    def send_json(self, payload, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/dashboard":
            self.send_json(load_dashboard())
            return
        if parsed.path == "/api/search":
            params = parse_qs(parsed.query)
            query = params.get("q", [""])[0].strip()
            topic = params.get("topic", [""])[0].strip()
            record_type = params.get("type", [""])[0].strip()
            dashboard = load_dashboard()
            rows = search_records(dashboard, query, topic, record_type)
            self.send_json({"query": query, "results": rows, "count": len(rows)})
            return
        if parsed.path == "/api/chat/status":
            self.send_json(
                {
                    "configured": bool(config_value("DEEPSEEK_API_KEY")),
                    "model": config_value("DEEPSEEK_MODEL", "deepseek-v4-flash"),
                }
            )
            return
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/chat":
            self.send_json({"error": "Not found"}, status=404)
            return
        try:
            payload = self.read_json_body()
        except json.JSONDecodeError:
            self.send_json({"error": "JSON 格式错误"}, status=400)
            return
        question = str(payload.get("question", "")).strip()
        history = payload.get("history") if isinstance(payload.get("history"), list) else []
        if not question:
            self.send_json({"error": "问题不能为空"}, status=400)
            return
        dashboard = load_dashboard()
        rows = search_records(dashboard, question, limit=8)
        evidence = [evidence_from_record(row, dashboard, index + 1) for index, row in enumerate(rows)]
        answer, api_error = call_deepseek(question, evidence, history)
        provider = "deepseek"
        if not answer:
            provider = "local_retrieval"
            answer = local_answer(question, evidence, api_error)
        self.send_json(
            {
                "answer": answer,
                "evidence": evidence,
                "provider": provider,
                "model": config_value("DEEPSEEK_MODEL", "deepseek-v4-flash"),
                "api_error": api_error,
            }
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NLP 2026 Research Radar demo server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8010)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), RadarHandler)
    print(f"NLP 2026 Research Radar running at http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
