const routes = {
  "/": { view: "overview", title: "总览" },
  "/hotspots": { view: "hotspots", title: "热点" },
  "/chat": { view: "chat", title: "问答" },
  "/knowledge": { view: "knowledge", title: "知识库" },
};

const state = {
  dashboard: null,
  activeType: "",
  activeTopic: "",
  results: [],
  chatMessages: [],
  chatEvidence: [],
  currentView: "overview",
};

const typeLabel = {
  paper: "论文",
  call_topic: "征稿主题",
  shared_task: "共享任务",
};

const barPalette = [
  "#116a5b",
  "#28728a",
  "#5f6f36",
  "#8a5c1f",
  "#7a6248",
  "#4f6b7f",
  "#6e6a3d",
  "#8b5148",
  "#5f6a72",
  "#7a6a58",
];

function $(selector) {
  return document.querySelector(selector);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function topicName(topicId) {
  const topic = state.dashboard.topics[topicId];
  return topic ? topic.label : topicId;
}

function cleanTitle(title) {
  return String(title || "")
    .replace(/\$\\texttt\{([^}]+)\}\$/g, "$1")
    .replace(/\\texttt\{([^}]+)\}/g, "$1")
    .replace(/\$\\infty\$/g, "Infinity")
    .replace(/\\infty/g, "Infinity")
    .replace(/\$([A-Za-z0-9]+)\^(\d+)\$/g, "$1$2")
    .replace(/\$([A-Za-z0-9]+)\$/g, "$1")
    .replace(/\$/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function normalizePath(pathname) {
  return routes[pathname] ? pathname : "/";
}

function applyRoute() {
  const requestedPath = window.location.pathname;
  const path = normalizePath(requestedPath);
  const route = routes[path];
  state.currentView = route.view;

  document.querySelectorAll("[data-view]").forEach((view) => {
    view.hidden = view.dataset.view !== route.view;
  });

  document.querySelectorAll(".nav-link").forEach((link) => {
    const active = link.dataset.route === path;
    link.classList.toggle("active", active);
    if (active) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
  });

  document.title = `${route.title} · NLP 2026 Research Radar`;
  if (requestedPath !== path) {
    history.replaceState({}, "", path);
  }
  window.scrollTo({ top: 0, left: 0, behavior: "instant" });

  if (route.view === "knowledge" && state.dashboard) {
    search();
  }
}

function bindRouting() {
  document.querySelectorAll(".nav-link").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      const route = link.dataset.route || "/";
      history.pushState({}, "", route);
      applyRoute();
    });
  });
  window.addEventListener("popstate", applyRoute);
}

function renderMetrics() {
  const { metadata, topics, conference_status } = state.dashboard;
  $("#builtAt").textContent = metadata.built_at;
  $("#datasetNote").textContent = metadata.note;
  $("#recordCount").textContent = metadata.records;
  $("#paperCount").textContent = metadata.paper_records;
  $("#topicCount").textContent = Object.keys(topics).length;
  $("#sourceCount").textContent = conference_status.length;
}

function renderTrendSnapshot() {
  const rows = Object.entries(state.dashboard.aggregates.trend_counts || {}).slice(0, 8);
  const max = Math.max(...rows.map(([, count]) => count), 1);
  $("#trendSnapshot").innerHTML = rows
    .map(([label, count]) => {
      const width = Math.max(6, (count / max) * 100).toFixed(1);
      return `
        <div class="mini-rank-row">
          <span>${label}</span>
          <b>${count}</b>
          <i style="--rank-width:${width}%"></i>
        </div>
      `;
    })
    .join("");
}

function renderPaperSamples() {
  const papers = state.dashboard.records
    .filter((record) => record.record_type === "paper")
    .slice(0, 24);
  const select = $("#paperSampleSelect");
  if (!select) return;
  select.innerHTML = papers
    .map((record, index) => `<option value="${record.id}">${index + 1}. ${cleanTitle(record.title)}</option>`)
    .join("");

  const renderSelected = () => {
    const record = papers.find((entry) => entry.id === select.value) || papers[0];
    if (!record) return;
    const terms = (record.top_terms || [])
      .slice(0, 6)
      .map((term) => `<span class="term">${term}</span>`)
      .join("");
    $("#paperSampleDetail").innerHTML = `
      <h3>${cleanTitle(record.title)}</h3>
      <p>${record.venue} · ${record.track} · ${topicName(record.primary_topic)}</p>
      <div class="term-row">${terms}</div>
      <button class="secondary sample-open" type="button">在知识库查看</button>
    `;
    $(".sample-open").addEventListener("click", () => {
      history.pushState({}, "", "/knowledge");
      applyRoute();
      selectRecord(record);
    });
  };

  select.addEventListener("change", renderSelected);
  if (papers.length) {
    select.value = papers[0].id;
    renderSelected();
  }
}

function sourceTone(status) {
  if (status.includes("已公开")) return "source-ready";
  if (status.includes("Coming soon") || status.includes("仍处于")) return "source-pending";
  return "source-watch";
}

function sourceShortStatus(source) {
  if (source.name === "EACL 2026") return "已公开录用论文";
  if (source.name === "ACL 2026") return "录用已通知，论文页待公开";
  if (source.name === "EMNLP 2026") return "评审中，录用通知未到";
  if (source.name === "CCL 2026") return "征稿阶段";
  if (source.name === "NLPCC 2026") return "征稿与共享任务阶段";
  return source.status;
}

function compactSourceDate(date) {
  return String(date || "").replace(/2026-/g, "").replace(/\s*至\s*/g, " 至 ");
}

function renderSourceSummary() {
  $("#sourceSummary").innerHTML = state.dashboard.conference_status
    .map((source) => {
      const tone = sourceTone(source.status);
      return `
        <article class="source-card ${tone}">
          <div>
            <strong>${source.name}</strong>
            <span>${compactSourceDate(source.date)}</span>
          </div>
          <p>${sourceShortStatus(source)}</p>
          <a href="${source.source}" target="_blank" rel="noreferrer">来源</a>
        </article>
      `;
    })
    .join("");
}

function renderTopicSelect() {
  const select = $("#topicSelect");
  select.innerHTML = "";
  const counts = state.dashboard.aggregates.topic_counts;
  Object.entries(state.dashboard.topics).forEach(([id, topic]) => {
    const option = document.createElement("option");
    option.value = id;
    option.textContent = `${topic.label} (${counts[id] || 0})`;
    select.appendChild(option);
  });
  const first = Object.keys(counts)[0] || Object.keys(state.dashboard.topics)[0];
  state.activeTopic = first;
  select.value = first;
  select.addEventListener("change", () => {
    state.activeTopic = select.value;
    renderTopicBars();
    renderTopicDetail();
  });
}

function barColor(index, ratio) {
  if (ratio >= 0.72) return barPalette[0];
  if (ratio >= 0.36) return barPalette[(index % 3) + 1];
  if (ratio >= 0.16) return barPalette[(index % 3) + 4];
  return barPalette[(index % 3) + 7];
}

function renderTopicBars() {
  const counts = state.dashboard.aggregates.topic_counts;
  const rows = Object.entries(counts);
  const max = Math.max(...rows.map(([, count]) => count), 1);
  const wrap = $("#topicBars");
  wrap.innerHTML = "";

  rows.forEach(([topicId, count], index) => {
    const ratio = count / max;
    const width = Math.max(5, ratio * 100).toFixed(1);
    const color = barColor(index, ratio);
    const row = document.createElement("button");
    row.className = `bar-row ${topicId === state.activeTopic ? "active" : ""}`;
    row.type = "button";
    row.style.setProperty("--bar-width", `${width}%`);
    row.style.setProperty("--bar-color", color);
    row.setAttribute("aria-label", `${topicName(topicId)} ${count} 条，占最高频主题的 ${Math.round(ratio * 100)}%`);
    row.setAttribute("aria-pressed", topicId === state.activeTopic ? "true" : "false");
    row.addEventListener("click", () => {
      state.activeTopic = topicId;
      $("#topicSelect").value = topicId;
      renderTopicBars();
      renderTopicDetail();
    });
    row.innerHTML = `
      <span class="bar-label">${topicName(topicId)}</span>
      <span class="bar-track"><span class="bar-fill"></span></span>
      <span class="bar-count">${count}</span>
    `;
    wrap.appendChild(row);
  });
}

function renderTopicDetail() {
  const topic = state.dashboard.topics[state.activeTopic];
  if (!topic) return;
  $("#topicTitle").textContent = topic.label;
  const count = state.dashboard.aggregates.topic_counts[state.activeTopic] || 0;
  const paperCount = state.dashboard.records.filter((record) => record.record_type === "paper" && record.topic_ids.includes(state.activeTopic)).length;
  $("#topicAnchor").textContent = `当前公开数据中，该方向匹配到 ${count} 条记录，其中论文样本约 ${paperCount} 条。可优先查看高频关键词和代表论文，再决定是否适合作为项目主题。`;
  const terms = state.dashboard.topic_terms[state.activeTopic] || [];
  $("#topicTerms").innerHTML = terms.length
    ? terms.map((term) => `<span class="term">${term}</span>`).join("")
    : '<span class="term">暂无关键词</span>';
}

function renderHotspotTable() {
  const counts = state.dashboard.aggregates.topic_counts;
  const rows = Object.entries(counts);
  const max = Math.max(...rows.map(([, count]) => count), 1);
  $("#hotspotTable").innerHTML = `
    <div class="table-row table-head">
      <span>研究主题</span><span>记录</span><span>论文</span><span>占比</span><span>高频词</span>
    </div>
    ${rows
      .map(([topicId, count]) => {
        const papers = state.dashboard.records.filter(
          (record) => record.record_type === "paper" && record.topic_ids.includes(topicId)
        ).length;
        const ratio = Math.round((count / max) * 100);
        const terms = (state.dashboard.topic_terms[topicId] || []).slice(0, 4).join(" / ");
        return `
          <button class="table-row" type="button" data-topic-row="${topicId}">
            <span>${topicName(topicId)}</span>
            <span>${count}</span>
            <span>${papers}</span>
            <span>${ratio}%</span>
            <span>${terms || "暂无"}</span>
          </button>
        `;
      })
      .join("")}
  `;
  document.querySelectorAll("[data-topic-row]").forEach((row) => {
    row.addEventListener("click", () => {
      state.activeTopic = row.dataset.topicRow;
      $("#topicSelect").value = state.activeTopic;
      renderTopicBars();
      renderTopicDetail();
    });
  });
}

function renderTags(record) {
  const primary = record.primary_topic;
  const topicTags = (record.topic_ids || [])
    .map((id) => `<span class="tag ${id === primary ? "primary" : ""}">${topicName(id)}</span>`)
    .join("");
  const trendTags = (record.trend_flags || []).map((tag) => `<span class="tag">${tag}</span>`).join("");
  return topicTags + trendTags;
}

function selectRecord(record) {
  const topics = (record.topic_ids || []).map((id) => topicName(id)).join(" / ");
  const terms = (record.top_terms || []).map((term) => `<span class="term">${term}</span>`).join("");
  $("#recordDetail").innerHTML = `
    <h3>${cleanTitle(record.title)}</h3>
    <p><strong>作者/来源：</strong>${record.authors || "未提供"}</p>
    <p><strong>类型：</strong>${typeLabel[record.record_type] || record.record_type} · ${record.venue} · ${record.track}</p>
    <p><strong>研究主题：</strong>${topics}</p>
    <div class="term-row">${terms}</div>
    <p><a href="${record.source_url}" target="_blank" rel="noreferrer">打开官方来源</a></p>
  `;
}

function renderResults(rows) {
  const list = $("#resultList");
  list.innerHTML = "";
  if (!rows.length) {
    list.innerHTML = '<div class="result-item empty-result"><p class="result-title">没有匹配结果</p><span class="result-meta">换一个关键词，或清空筛选条件。</span></div>';
    return;
  }
  rows.slice(0, 80).forEach((record) => {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "result-item";
    item.innerHTML = `
      <p class="result-title">${cleanTitle(record.title)}</p>
      <div class="result-meta">
        <span>${typeLabel[record.record_type] || record.record_type}</span>
        <span>${record.venue}</span>
        <span>${record.track}</span>
      </div>
      <div class="tag-row">${renderTags(record)}</div>
    `;
    item.addEventListener("click", () => selectRecord(record));
    list.appendChild(item);
  });
  selectRecord(rows[0]);
}

async function search() {
  const query = $("#queryInput").value.trim();
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (state.activeType) params.set("type", state.activeType);
  const response = await fetch(`/api/search?${params.toString()}`);
  const payload = await response.json();
  state.results = payload.results || [];
  if (query && state.activeType && state.results.length === 0) {
    const fallbackParams = new URLSearchParams();
    fallbackParams.set("type", state.activeType);
    const fallbackResponse = await fetch(`/api/search?${fallbackParams.toString()}`);
    const fallbackPayload = await fallbackResponse.json();
    state.results = fallbackPayload.results || [];
  }
  renderResults(state.results);
}

function formatAnswer(text) {
  return escapeHtml(text).replace(/\n/g, "<br>");
}

function renderChatMessages() {
  const wrap = $("#chatMessages");
  if (!wrap) return;
  wrap.innerHTML = state.chatMessages
    .map((message) => {
      const roleLabel = message.role === "user" ? "你" : "Paper Copilot";
      const loading = message.loading ? " loading" : "";
      return `
        <article class="message ${message.role}${loading}">
          <span>${roleLabel}</span>
          <p>${formatAnswer(message.content)}</p>
        </article>
      `;
    })
    .join("");
  wrap.scrollTop = wrap.scrollHeight;
}

function renderChatEvidence(evidence) {
  const wrap = $("#chatEvidence");
  if (!wrap) return;
  if (!evidence || !evidence.length) {
    wrap.innerHTML = '<p class="muted">还没有召回证据。</p>';
    return;
  }
  wrap.innerHTML = evidence
    .map((item) => {
      const topics = (item.topic_labels || []).slice(0, 2).map((topic) => `<span class="tag primary">${escapeHtml(topic)}</span>`).join("");
      const terms = (item.top_terms || []).slice(0, 4).map((term) => `<span class="term">${escapeHtml(term)}</span>`).join("");
      return `
        <article class="evidence-card">
          <div class="evidence-ref">${escapeHtml(item.ref)}</div>
          <h4>${escapeHtml(cleanTitle(item.title))}</h4>
          <p>${escapeHtml(item.venue)} · ${escapeHtml(item.track)}</p>
          <div class="tag-row">${topics}</div>
          <div class="term-row compact">${terms}</div>
          <a href="${escapeHtml(item.source_url)}" target="_blank" rel="noreferrer">来源</a>
        </article>
      `;
    })
    .join("");
}

async function updateApiStatus() {
  const badge = $("#apiStatus");
  if (!badge) return;
  try {
    const response = await fetch("/api/chat/status");
    const payload = await response.json();
    badge.textContent = payload.configured ? `DeepSeek 已连接 · ${payload.model}` : "DeepSeek 未配置 · 使用本地证据回答";
    badge.classList.toggle("ready", Boolean(payload.configured));
  } catch {
    badge.textContent = "DeepSeek 状态未知";
  }
}

async function askQuestion(question) {
  const clean = question.trim();
  if (!clean) return;
  $("#chatInput").value = "";
  state.chatMessages.push({ role: "user", content: clean });
  state.chatMessages.push({ role: "assistant", content: "正在检索论文知识库并组织回答...", loading: true });
  renderChatMessages();
  renderChatEvidence([]);

  const history = state.chatMessages
    .filter((message) => !message.loading)
    .slice(-8)
    .map((message) => ({ role: message.role, content: message.content }));

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: clean, history }),
    });
    const payload = await response.json();
    const pending = state.chatMessages.findLast((message) => message.loading);
    if (pending) {
      pending.content = payload.answer || payload.error || "没有生成回答。";
      pending.loading = false;
    }
    state.chatEvidence = payload.evidence || [];
    renderChatEvidence(state.chatEvidence);
    updateApiStatus();
  } catch (error) {
    const pending = state.chatMessages.findLast((message) => message.loading);
    if (pending) {
      pending.content = `请求失败：${error.message}`;
      pending.loading = false;
    }
  }
  renderChatMessages();
}

function initChat() {
  state.chatMessages = [
    {
      role: "assistant",
      content: "我是这份 2026 NLP 论文知识库的问答助手。你可以问研究方向、代表论文、共享任务，或者让系统给出带证据的项目建议。",
    },
  ];
  renderChatMessages();
  renderChatEvidence([]);
  updateApiStatus();
}

function bindControls() {
  $("#searchButton")?.addEventListener("click", search);
  $("#resetButton")?.addEventListener("click", () => {
    $("#queryInput").value = "";
    state.activeType = "";
    document.querySelectorAll(".chip").forEach((chip) => chip.classList.remove("active"));
    document.querySelector('.chip[data-type=""]').classList.add("active");
    search();
  });
  $("#queryInput")?.addEventListener("keydown", (event) => {
    if (event.key === "Enter") search();
  });
  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".chip").forEach((item) => item.classList.remove("active"));
      chip.classList.add("active");
      state.activeType = chip.dataset.type || "";
      search();
    });
  });
  $("#chatForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    askQuestion($("#chatInput").value);
  });
  document.querySelectorAll("[data-question]").forEach((button) => {
    button.addEventListener("click", () => askQuestion(button.dataset.question || ""));
  });
}

async function init() {
  bindRouting();
  const response = await fetch("/api/dashboard");
  state.dashboard = await response.json();
  renderMetrics();
  renderTrendSnapshot();
  renderPaperSamples();
  renderSourceSummary();
  renderTopicSelect();
  renderTopicBars();
  renderTopicDetail();
  renderHotspotTable();
  initChat();
  bindControls();
  applyRoute();
  if (state.currentView === "knowledge") {
    await search();
  }
}

init().catch((error) => {
  document.body.innerHTML = `<main class="workspace"><section class="panel"><h2>数据加载失败</h2><p>${error.message}</p></section></main>`;
});
