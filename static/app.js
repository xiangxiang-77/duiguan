const $ = (id) => document.getElementById(id);

let demoTopics = [];
let zhihuConfigured = false;

async function api(path, options) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data.detail || data.message || res.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

async function boot() {
  try {
    const health = await api("/api/health");
    zhihuConfigured = !!health.zhihu_configured;
    $("status").textContent = zhihuConfigured
      ? "已检测到知乎开放平台密钥，可以对任意问题做实时对照。结果会标明来自实时检索还是演示样本。"
      : "尚未配置开放平台密钥。演示问题可完整走完对照流程；结果来自项目内置样本，不是知乎实时检索。";
    $("hint").textContent = zhihuConfigured
      ? "点选演示问题会走样本对照；输入新问题并点「开始对照」将调用知乎与全网搜索。"
      : "请点选下面的演示问题，或输入与样本相同的问题后点「开始对照」。自定义新问题需要配置知乎 Access Secret。";
    $("run-live").disabled = false;
    const topics = await api("/api/demo-topics");
    demoTopics = topics.topics || [];
    renderDemoChips(demoTopics);
    if (zhihuConfigured) {
      loadHot().catch(() => {});
    }
    if (demoTopics.length) {
      const first = demoTopics[0];
      $("query").value = first.query;
      markActiveChip(first.id);
      await run({ topic_id: first.id, query: first.query, mode: "demo" }, { scroll: false });
    }
  } catch (err) {
    $("status").textContent = "无法连接到对观服务，请确认页面地址是否正确、服务是否已启动。";
  }
}

function renderDemoChips(topics) {
  const chips = $("chips");
  chips.innerHTML = "";
  topics.forEach((topic) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip";
    btn.dataset.topicId = topic.id;
    btn.textContent = topic.query;
    btn.addEventListener("click", () => {
      $("query").value = topic.query;
      markActiveChip(topic.id);
      run({ topic_id: topic.id, query: topic.query, mode: "demo" });
    });
    chips.appendChild(btn);
  });
}

async function loadHot() {
  const data = await api("/api/hot");
  if (data.mode !== "live" || !data.items || !data.items.length) return;
  const wrap = $("hot-wrap");
  const box = $("hot-chips");
  box.innerHTML = "";
  data.items.slice(0, 8).forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip";
    btn.textContent = item.title;
    btn.addEventListener("click", () => {
      $("query").value = item.title;
      markActiveChip("");
      run({ query: item.title, mode: "live" });
    });
    box.appendChild(btn);
  });
  wrap.classList.remove("hidden");
}

function markActiveChip(topicId) {
  document.querySelectorAll("#chips .chip").forEach((btn) => {
    btn.classList.toggle("active", !!topicId && btn.dataset.topicId === topicId);
  });
}

function render(result) {
  const box = $("result");
  box.classList.remove("hidden");
  const isDemo = result.mode === "demo";
  $("mode-note").textContent = (isDemo ? "演示模式 · " : "实时检索 · ") + result.mode_note;
  $("query-echo").textContent = result.query ? "问题：" + result.query : "";
  $("stats-line").textContent = formatStats(result, isDemo);
  $("briefing").textContent = result.briefing;
  $("questions").innerHTML = result.open_questions.map((q) => `<li>${escapeHtml(q)}</li>`).join("");
  $("board").innerHTML = result.viewpoints
    .map((vp) => {
      const ev = (vp.evidence || [])
        .map((item) => {
          const title = item.title
            ? item.url
              ? `<p class="ev-title"><a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a></p>`
              : `<p class="ev-title">${escapeHtml(item.title)}</p>`
            : "";
          return `<div class="evidence">
            <span class="badge ${item.source}">${sourceLabel(item.source)}</span>
            ${item.author ? `<span>${escapeHtml(item.author)}</span>` : ""}
            ${title}
            <p>${escapeHtml(item.quote)}</p>
          </div>`;
        })
        .join("");
      const pct = Math.round((vp.support_weight || 0) * 100);
      return `<article class="card">
        <h3>${escapeHtml(vp.name)}</h3>
        <p class="weight">材料占比约 ${pct}%</p>
        <p>${escapeHtml(vp.summary)}</p>
        ${ev}
      </article>`;
    })
    .join("");
  $("tensions").innerHTML = (result.tensions || [])
    .map(
      (t) => `<div class="tension"><strong>${escapeHtml(t.left)} / ${escapeHtml(t.right)}</strong><p>${escapeHtml(t.note)}</p></div>`
    )
    .join("") || "<p>暂未形成明确对立面。</p>";
  $("path").innerHTML = (result.learning_path || [])
    .map((step) => {
      const title = step.url
        ? `<a href="${escapeHtml(step.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(step.title)}</a>`
        : escapeHtml(step.title);
      return `<li><strong>${title}</strong> — ${escapeHtml(step.why)}</li>`;
    })
    .join("");
  if (result.warnings && result.warnings.length) {
    $("mode-note").textContent += " " + result.warnings.join(" ");
  }
}

function formatStats(result, isDemo) {
  const stats = result.stats || {};
  const parts = [];
  if (isDemo) {
    parts.push("数据来源：演示样本（非知乎实时结果）");
  } else {
    parts.push("数据来源：实时检索");
  }
  if (stats.documents) parts.push(`${stats.documents} 条材料`);
  if (stats.zhihu) parts.push(`知乎 ${stats.zhihu}`);
  if (stats.web) parts.push(`全网 ${stats.web}`);
  if (stats.fixture) parts.push(`演示样本 ${stats.fixture}`);
  if (stats.viewpoints) parts.push(`${stats.viewpoints} 种立场`);
  return parts.join(" · ");
}

function sourceLabel(source) {
  if (source === "zhihu") return "知乎";
  if (source === "web") return "全网";
  return "演示样本";
}

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function setBusy(busy) {
  ["run-demo", "run-live"].forEach((id) => {
    const btn = $(id);
    btn.disabled = busy;
    btn.classList.toggle("busy", busy);
  });
  document.querySelectorAll(".chip").forEach((btn) => {
    btn.disabled = busy;
  });
}

async function run(payload, options = {}) {
  $("hint").textContent = "正在整理对照…";
  setBusy(true);
  try {
    const result = await api("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    render(result);
    if (options.scroll !== false) {
      $("result").scrollIntoView({ behavior: "smooth", block: "start" });
    }
    $("query").value = result.query || $("query").value;
    $("hint").textContent = result.mode === "demo"
      ? "对照完成。当前展示的是演示样本，可以把任一立场的摘录作为讲解起点。"
      : "对照完成。当前展示的是实时检索结果，可以把任一立场的摘录作为讲解起点。";
  } catch (err) {
    $("hint").innerHTML = `<span id="error">${escapeHtml(err.message)}</span>`;
  } finally {
    setBusy(false);
  }
}

$("run-demo").addEventListener("click", () => {
  const query = $("query").value.trim();
  const match = demoTopics.find((t) => t.query === query);
  markActiveChip(match ? match.id : "");
  run(match ? { topic_id: match.id, query, mode: "demo" } : { query, mode: "demo" });
});
$("run-live").addEventListener("click", () => {
  const query = $("query").value.trim();
  const match = demoTopics.find((t) => t.query === query);
  if (!zhihuConfigured && match) {
    markActiveChip(match.id);
    run({ topic_id: match.id, query, mode: "demo" });
    return;
  }
  markActiveChip(match && !zhihuConfigured ? match.id : "");
  run({ query, mode: "auto" });
});
$("query").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    $("run-live").click();
  }
});

boot();
