"use strict";
const $ = (q) => document.querySelector(q);
const $$ = (q) => Array.from(document.querySelectorAll(q));
const h = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const pages = {
  import: ["教材提取", "Extraction", "M4 5h6l2 2h8v12H4z M12 10v6m-3-3 3 3 3-3"],
  studio: ["配音工作台", "Voice studio", "M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4"],
  check: ["质量检查", "Quality review", "M7 5H4v16h16V5h-3M8 3h8v4H8zM8 13l3 3 5-5"],
  queue: ["生成队列", "Audio exports", "M4 6h16M4 12h8M4 18h8M16 11l6 4-6 4z"],
  help: ["使用指南", "Guide", "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14"],
};
const paths = {
  play: "M7 4l13 8-13 8z",
  filter: "M3 7h5m4 0h9M3 17h9m4 0h5M8 4v6h4V4zM12 14v6h4v-6z",
  stop: "M6 6h12v12H6z",
  add: "M12 5v14M5 12h14",
  close: "M6 6l12 12M6 18 18 6",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
  edit: "M5 15 16 4l4 4L9 19l-5 1zM14 6l4 4",
  search: "M10 17a7 7 0 1 0 0-14 7 7 0 1 0 0 14m5-2 6 6",
  batch: "M4 5h11M4 12h9M4 19h9M16 10l6 4-6 4z",
};
const icon = (k, size = 16) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k] || pages[k][2]}"/></svg>`;
const btn = (action, label, cls = "", id = "", ico = "") =>
  `<button type="button" data-act="${action}" data-key="${h(id)}" class="${cls}">${ico ? icon(ico) : ""}${h(label)}</button>`;
const tag = (label, cls = "") => `<span class="tag ${cls}">${h(label)}</span>`;
const option = (val, label, selected) =>
  `<option value="${h(val)}" ${val === selected ? "selected" : ""}>${h(label)}</option>`;
const blank = (title, extra = "") => `<div class="empty">${h(title)}${extra}</div>`;
const pad = (n) => String(n).padStart(2, "0");
const clock = (ms) => pad(Math.floor(ms / 60000)) + ":" + pad(Math.floor(ms / 1000) % 60);
const seconds = (ms) => (ms / 1000).toFixed(1) + " 秒";
const kind = { dialogue: "对话", monologue: "独白", mixed: "旁白与对话", unknown: "未分类" };
const statuses = {
  ready: "已完成",
  queued: "排队中",
  working: "生成中",
  failed: "生成失败",
  cancelled: "已取消",
  stopping: "取消中",
};
const labels = { new: "可入库", duplicate: "重复跳过", conflict: "同位置异稿", check: "需复核" };
const running = (j) => ["queued", "working", "stopping"].includes(j.status);
const needs = (l) => l.issues.length > 0;
const byId = (id) => data.lessons.find((x) => x.id === id);
const currentJob = (l, condition = () => true) =>
  data.jobs.find((j) => j.lesson === l.id && j.rev === l.rev && condition(j));
const finished = (l) => currentJob(l, (j) => j.status === "ready");
const stateOf = (l) =>
  needs(l) ? "check" : currentJob(l, running) ? "working" : finished(l) ? "ready" : "new";
const states = { check: "待复核", working: "生成中", ready: "已生成", new: "待生成" };
const speakers = (l) => [...new Set(l.lines.map((x) => x.speaker))];
const numberField = (name, value, low, high, attrs = "") =>
  `<input type="number" aria-label="${h(name)}" min="${low}" max="${high}" required value="${value}" ${attrs}>`;
const sample = `Unit 7 | The art room
[Listening]
Listen and choose the correct time.
Mia: Can we use the art room at noon?
Leo: The room will open at half past twelve.
[Questions]
1. When will the room open?
Answer: Half past twelve.`;
const monologueSample = `Unit 8 | Park
[Monologue]
We are here in the forest.
Listen to the birds.
They sing at dawn.
[Questions]
Which animals did you hear?`;
const repair = `Eli: Have you seen my blue notebook?
Rae: I found it on the bench outside the art room.
Eli: Thank you. I'll put it in my bag now.`;
const defaults = () => ({ edition: "", kind: "", state: "", query: "" });
let data,
  page = "studio",
  filtersOpen = false,
  selected = "",
  filters = defaults(),
  book = { edition: "Practice 1", raw: sample },
  parts = null,
  lastBatch = null;
let drafts = new Map();
const draft = (l) => drafts.get(l.id) || l;
function render() {
  $("#nav").innerHTML =
    Object.entries(pages)
      .map(
        ([key, [cn]]) =>
          `<button data-act="page" data-key="${key}" ${page === key ? 'aria-current="page"' : ""}>${icon(key, 18)}<span>${cn}</span>${key === "check" && data.lessons.some(needs) ? tag(data.lessons.filter(needs).length) : ""}</button>`,
      )
      .join("");
  const voices = data.audio.voices.length;
  $("#engine").innerHTML =
    `${data.audio.engine === "meSpeak" ? "浏览器工作区" : "本地工作区"}<small>${voices ? h(data.audio.engine) + " · " + voices + " 种英语声线" : "未检测到英语声线"}</small>`;
  const actions = {
    studio: "",
    import: btn("page", "返回工作台", "", "studio"),
    queue: btn("refresh", "刷新队列") + btn("batch", "批量生成", "primary", "", "batch"),
    check: btn("page", "查看教材", "", "import"),
    help: btn("page", "开始配音", "primary", "studio"),
  };
  $("#heading").hidden = page === "studio";
  $("#heading").innerHTML = page === "studio" ? "" :
    `<div><small>LISTENING LAB &nbsp; / &nbsp; ${pages[page][1].toUpperCase()}</small><h1>${pages[page][0]}</h1></div><div class="row">${actions[page]}</div>`;
  document.title = pages[page][0] + " · Listening Lab";
  $("#view").innerHTML = { studio, import: ingestion, queue, check, help }[page]();
}
function filter(name, label, values, all) {
  return `<label class="filter">${label}<select data-filter="${name}">${option("", all, filters[name])}${Object.entries(
    values,
  )
    .map(([v, t]) => option(v, t, filters[name]))
    .join("")}</select></label>`;
}
function visible() {
  return data.lessons.filter(
    (l) =>
      (!filters.edition || filters.edition === l.edition) &&
      (!filters.kind || filters.kind === l.kind) &&
      (!filters.state || filters.state === stateOf(l)) &&
      [l.title, l.unit, l.edition, l.id, ...speakers(l)]
        .join(" ")
        .toLowerCase()
        .includes(filters.query.trim().toLowerCase()),
  );
}
function studio() {
  const versions = Object.fromEntries(data.lessons.map((l) => [l.edition, l.edition]));
  const count = data.lessons.filter(needs).length;
  return `<div class="shelf">
  <label class="picker"><span>听力材料</span><select class="pool" id="pool" aria-label="听力材料"></select></label>
  <button type="button" data-act="filters" aria-controls="finder" aria-expanded="${filtersOpen}">${icon("filter")}搜索与筛选</button>
  ${btn("batch", "批量生成", "", "", "batch")}
</div>
<div class="filters" id="finder" ${filtersOpen ? "" : "hidden"}>
  <label class="search">${icon("search")}<input id="query" type="search" value="${h(filters.query)}" placeholder="搜索课名、单元或角色" aria-label="搜索课名、单元或角色"></label>
  ${filter("edition", "教材版本", versions, "全部版本")}${filter("kind", "类型", kind, "全部类型")}${filter("state", "状态", states, "全部状态")}${btn("reset", "重置", "link")}
  <span class="sub">${data.lessons.length - count} 课文稿完整 &nbsp; · &nbsp; ${count} 课待复核</span>
</div>
${data.audio.voices.length ? "" : `<div class="warning row">${h(data.audio.message)}${btn("page", "查看配置方法", "link", "help")}</div>`}
<div id="detail"></div>`;
}
function drawOptions(lessons = visible()) {
  const picker = $("#pool");
  picker.disabled = lessons.length === 0;
  picker.innerHTML = lessons.map((l) => {
    const state = drafts.has(l.id) ? "未保存" : states[stateOf(l)];
    return option(l.id, `${l.edition} · ${l.unit} · ${l.title} · ${state}`, selected);
  }).join("") || option("", "暂无材料", "");
  const toggle = $('[data-act="filters"]');
  toggle.classList.toggle("active", Object.values(filters).some(Boolean));
}
function drawList() {
  const lessons = visible();
  if (!lessons.some((x) => x.id === selected)) selected = lessons[0]?.id || "";
  drawOptions(lessons);
  $("#detail").innerHTML = selected
    ? detail(byId(selected))
    : data.lessons.length
      ? blank("没有符合条件的材料", btn("reset", "清空筛选"))
      : blank("从第一份教材开始", btn("page", "导入教材", "primary", "import"));
}
function previewControl(i, label) {
  return `<button class="listen" data-act="preview" aria-label="${h(label)}" title="${h(label)}" data-key="${i}" ${!data.audio.voices.length ? "disabled" : ""}>${icon("play", 15)}</button>`;
}
function roleRows(l) {
  const voices = data.audio.voices;
  return speakers(l)
    .map((speaker, i) => {
      const route = draft(l).routes[speaker];
      return `<div class="routing tone-${i % 5}" data-role="${i}"><span class="person"><strong>${h(speaker)}</strong> <span class="sub">${l.lines.filter((x) => x.speaker === speaker).length} 句</span></span>
<select aria-label="${h(speaker)} 的声线" ${!voices.length ? "disabled" : ""}>${voices.map((v) => option(v.id, v.name + " · " + v.lang, route.voice)).join("") || option("", "暂无声线", "")}</select>
<label class="filter">${numberField(speaker + " 的语速", route.wpm, 100, 210)}<span>词/分</span></label>${previewControl(
        l.lines.findIndex((x) => x.speaker === speaker),
        "试听 " + speaker + " 的声线",
      )}</div>`;
    })
    .join("");
}
function renderControls(l) {
  const busy = currentJob(l, running),
    ready = finished(l),
    last = currentJob(l),
    dirty = drafts.has(l.id);
  let label = busy
    ? btn("page", statuses[busy.status] + " " + busy.done + "/" + busy.total, "primary", "queue")
    : `<button class="primary" data-act="generate" ${data.audio.voices.length ? "" : "disabled"}>${icon("studio")}${dirty ? "保存并生成" : ready ? "重新生成" : "生成音频"}</button>`;
  return `<span class="sub">${dirty ? "有未保存的配音设置" : last?.status === "failed" ? "上次生成失败" : ready ? "整课 " + seconds(ready.duration) : "整课 WAV · 字幕 · 角色分轨"}</span><div class="row">${dirty ? btn("save", "保存设置") : last?.status === "failed" ? btn("page", "查看原因", "link", "queue") : ""}${ready ? btn("result", dirty ? "查看已存版本" : "试听成品", "", ready.id, "play") : ""}${label}</div>`;
}
// A column is one line in the script. Durations come from the final WAV.
function tracks(l, roles) {
  const disabled = data.audio.voices.length ? "" : "disabled";
  return `<div class="deck">
  <button type="button" id="playAll" data-act="rehearse" ${disabled}>
    <span>${icon("play", 24)}</span><b>连播台词</b>
  </button>
  <div class="lanes" role="group" aria-label="台词顺序">
    <div class="tape" style="--turns:${l.lines.length};--voices:${roles.length}">
      ${roles.map((name, i) => `<strong class="lane tone-${i % 5}" style="grid-row:${i+1}" title="${h(name)}">${h(name)}</strong>`).join("")}
      ${l.lines.map((c, i) => {
        const role = roles.indexOf(c.speaker);
        return `<button type="button" data-act="preview" data-key="${i}" class="clip tone-${role % 5}"
          style="grid-row:${role+1};grid-column:${i+2}" aria-label="试听第 ${i+1} 句 · ${h(c.speaker)}"
          title="${h(c.speaker)} · ${h(c.text)}" ${disabled}>${icon("play", 12)}${pad(i+1)}</button>`;
      }).join("")}
    </div>
  </div>
</div>`;
}
function detail(l) {
  const roles = speakers(l);
  const editions = visible().filter((item) => item.title.toLowerCase() === l.title.toLowerCase());
  return `<section class="record">
<div class="record-head"><div>
  <small>${h(l.edition)} &nbsp; / &nbsp; ${h(l.unit)} &nbsp; · &nbsp; ${l.id} &nbsp; v${l.rev}</small>
  <h1 class="lessonTitle">${h(l.title)}</h1>
</div>
${editions.length > 1 ? `<div class="edition-tabs" role="group" aria-label="同名材料">
  <span>同名材料</span>${editions.map(item => `<button type="button" data-act="choose" data-key="${h(item.id)}" aria-pressed="${l.id === item.id}">${h(item.edition)} · ${h(item.unit)}</button>`).join("")}
</div>` : tag(kind[l.kind])}
</div>
${needs(l) ? "" : tracks(l, roles)}
</section>
${
  needs(l)
    ? `<article class="pad"><div class="warning">${l.issues.map(h).join("<br>")}</div><pre translate="no">${h(l.source)}</pre><div class="row">${btn("edit", "校对与补录", "primary", l.id, "edit")}${btn("source", "查看原文", "link", l.id)}</div></article>`
    : `<div class="desk">
<article class="script">
<div class="section"><h2>听力台词 <span class="sub">${l.lines.length} 句</span></h2>
<div class="row">${btn("source", "查看原文", "link", l.id)}${btn("edit", "编辑台词", "link", l.id, "edit")}</div></div>
<div class="lines">${l.lines.map((c, i) => `<div class="cue tone-${roles.indexOf(c.speaker) % 5}" data-cue="${i}">
  <small>${pad(i + 1)}</small><strong>${h(c.speaker)}</strong><span lang="en" translate="no">${h(c.text)}</span>${previewControl(i, "试听第 " + (i + 1) + " 句")}
</div>`).join("")}</div>
</article>
<article class="mixer">
<div class="section"><h2>语音分流</h2><label class="filter">句间停顿 ${numberField("句间停顿", draft(l).gap, 0, 5000, 'id="gap"')} 毫秒</label></div>
<div id="routing">${roleRows(l)}</div>
<small id="voiceNote"></small>
<div class="controls" id="controls">${renderControls(l)}</div>
</article>
</div>`
}`;
}
function paint() {
  render();
  if (page === "studio") {
    drawList();
    voiceNote();
  }
}
function voiceNote() {
  if (!$("#voiceNote")) return;
  const ids = $$("[data-role] select").map((s) => s.value);
  $("#voiceNote").textContent =
    ids.length !== new Set(ids).size ? "多位角色正在共用声线，可调整声线或语速来区分。" : "";
}

function historyList(b) {
  return `<details><summary>${h(b.edition)} · 提取 ${b.records.length} 条，新增 ${b.added.length} 条，重复 ${b.duplicates} 条</summary><p class="sub">${b.demo ? "模拟教材" : "本地导入"} · ${h(new Date(b.at).toLocaleString())} · 跳过 ${b.ignored} 行辅助文本</p>${b.records.map((r) => `<div class="row between entry">${r.id ? btn("open", r.unit + " · " + r.title, "link", r.id) : h(r.unit + " · " + r.title)}${tag(r.label === "new" ? "已入库" : labels[r.label])}</div>`).join("")}</details>`;
}
function ingestion() {
  return `<div class="importGrid"><article>
<div class="section"><h2>教材原稿</h2><select id="example" aria-label="载入教材示例"><option value="">载入示例…</option>${option("new", "新课模板")}${option("ambiguity", "独白复核示例")}${data.examples.map((x, i) => option(i, x.edition)).join("")}</select></div>
<div class="pad form">
<label>教材版本<input id="edition" maxlength="64" value="${h(book.edition)}" placeholder="为这批教材命名"></label>
<label>教材正文<textarea id="raw" maxlength="120000" rows="14" spellcheck="false">${h(book.raw)}</textarea></label>
<div class="row between">${btn("pick", "读取文件")}<input hidden type="file" accept="${data.pdf ? ".txt,.docx,.pdf" : ".txt,.docx"}" id="file">${btn("parse", "预览提取结果", "primary")}</div>
<small>支持粘贴或读取 TXT、DOCX${data.pdf ? "、文字版 PDF" : "，安装 pypdf 后可读文字版 PDF"}。文件上限 3 MiB，正文上限 12 万字。请仅使用有权处理的材料。</small>
</div></article><div class="stack"><article>
<div class="section"><h2>提取预览</h2>${btn("page", "查看格式", "link", "help")}</div><div id="parts">${previewMarkup()}</div></article>
<article><div class="section"><h2>导入记录</h2><small>最近 ${data.batches.length} 批</small></div><div class="pad">${data.batches.map(historyList).join("") || "<small>还没有导入记录</small>"}</div></article></div></div>`;
}
function previewMarkup() {
  if (lastBatch) {
    const pending = lastBatch.added.map(byId).filter(l => l && needs(l));
    return `<div class="pad"><p>已入库 ${lastBatch.added.length} 课，跳过 ${lastBatch.duplicates} 条重复。</p>
    ${pending.map(l => `<div class="row between entry"><strong>${h(l.title)}</strong>${btn("edit", "校对与补录", "primary", l.id, "edit")}</div>`).join("")}
    ${btn("open", "前往配音工作台", pending.length ? "link" : "primary", lastBatch.added[0] || "")}</div>`;
  }
  if (!parts)
    return `<div class="pad"><h3>先试一篇新课</h3><p>左侧已填入新课模板。点击预览，检查将被朗读的台词和跳过的行，再决定是否入库。</p><p class="sub">内置的三版模拟教材默认已入库。重新提取相同内容会标记为重复。</p></div>`;
  const count = parts.filter((x) => x.label !== "duplicate").length;
  return `<div class="pad"><div class="row between"><h3>提取 ${parts.length} 条 · 可新增 ${count} 条</h3>${count ? btn("commit", "确认入库", "primary") : tag("均已存在")}</div>
${parts
  .map(
    (
      p,
      i,
    ) => `<details ${!i ? "open" : ""}><summary>${h(p.unit)} · ${h(p.title)} &nbsp; ${tag(labels[p.label], ["check", "conflict"].includes(p.label) ? "amber" : "")}</summary><p class="sub">${kind[p.kind]} · ${p.lines.length} 句 · 跳过 ${p.ignored.length} 行</p>
${p.issues.length ? `<p>${p.issues.map(h).join(" ")}</p>` : ""}${p.label === "conflict" ? "<p>保留两份文稿，校对确认后可生成。</p>" : ""}
${p.review_lines?.length ? `<div class="warning">入库后可逐句恢复，确认前不会生成音频。
  ${p.review_lines.map(x => `<p translate="no">#${x.number} · ${h(x.text)}</p>`).join("")}</div>` : ""}
${p.lines.map((x) => `<p><strong>${h(x.speaker)}</strong> &nbsp; ${h(x.text)}</p>`).join("")}
${p.ignored.length ? `<small>已跳过</small><pre translate="no">${p.ignored.map(h).join("\n")}</pre>` : ""}</details>`,
  )
  .join("")}</div>`;
}
function check() {
  const flagged = data.lessons.filter(needs),
    diff = data.lessons.filter((l) =>
      data.lessons.some((x) => x.id !== l.id && x.title.toLowerCase() === l.title.toLowerCase()),
    );
  const list = (l, action) =>
    `<div class="row between entry"><div><small>${h(l.edition)} · ${h(l.unit)} · ${l.id}</small><h3>${h(l.title)}</h3><p>${needs(l) ? l.issues.map(h).join(" ") : h(l.lines[0]?.text)}</p></div>${btn(action, action === "edit" ? "校对与补录" : "查看课时", "", l.id)}</div>`;
  return `<div class="filters"><span>已入库 ${data.lessons.length} 课</span><span>文稿完整 ${data.lessons.length - flagged.length} 课</span><span>待复核 ${flagged.length} 课</span><span>共 ${data.lessons.reduce((a, x) => a + x.lines.length, 0)} 句</span></div><div class="importGrid"><div class="stack"><article><div class="section"><h2>待复核 ${tag(flagged.length, flagged.length ? "amber" : "")}</h2><small>复核前暂停生成</small></div><div class="pad">${flagged.map((l) => list(l, "edit")).join("") || blank("全部文稿已通过检查")}</div></article>
<article><div class="section"><h2>同名材料</h2></div><div class="pad"><small>不同版本或单元的同名稿各自保留。可查看首句，确认版本差异。</small>${diff.map((l) => list(l, "open")).join("") || blank("暂无同名材料")}</div></article></div>
<article><div class="section"><h2>去重与清洗记录</h2></div><div class="pad"><p>同版、同单元、同标题且文稿相同的材料只留一份。内容有差异时保留新稿，交给编辑复核。</p>${data.batches.map(historyList).join("") || blank("还没有导入记录")}</div></article></div>`;
}
function queue() {
  const jobs = data.jobs;
  return `<div class="filters"><span>处理中 ${jobs.filter(running).length}</span><span>已完成 ${jobs.filter((j) => j.status === "ready").length}</span><span>生成失败 ${jobs.filter((j) => j.status === "failed").length}</span><span class="end sub">最近 ${jobs.length} 个任务 · 按提交时间倒序</span></div>
<article><div class="section"><h2>生成记录</h2><small>每次生成独立保存</small></div>${
    jobs
      .map((j) => {
        const latest = byId(j.lesson),
          same = j.rev === latest?.rev,
          canRetry = ["failed", "cancelled"].includes(j.status) && same;
        return `<div class="job"><div><small>#${j.id} · ${h(j.edition)} · ${h(j.unit)} · v${j.rev} ${same ? "" : "（历史版本）"}</small>${btn("open", j.title, "link", j.lesson)}<small>${h(new Date(j.at).toLocaleString())}</small></div><div>${tag(statuses[j.status], j.status === "failed" ? "amber" : running(j) ? "blue" : "")}<small>${j.done} / ${j.total} 句 ${j.duration ? " · " + seconds(j.duration) : ""}</small>${j.error ? `<p>${h(j.error)}</p>` : ""}</div><div class="row">${j.status === "ready" ? btn("result", "试听成品", "", j.id, "play") + download(j.id, "lesson.zip", "下载 ZIP") : canRetry ? btn("retry", "重新生成", "", j.lesson) : ["queued", "working"].includes(j.status) ? btn("cancel", "取消生成", "", j.id) : ""}</div></div>`;
      })
      .join("") || blank("还没有生成任务", btn("page", "前往配音工作台", "primary", "studio"))
  }</article>`;
}
function help() {
  return `<article class="guide pad"><h2>从教材到听力音频</h2><p>使用三册虚构教材练习。初始数据共提取 9 条，去重后 8 课，7 课可配音，1 课待补录。</p>
<h3>01 &nbsp; 提取与清洗</h3><p>教材提取页可载入三种排版样例。每一节以 Unit、Module 或 Lesson 加编号和标题开头。单独一行写 [Listening]，下方每行写一位角色的英文台词。独白也可用 [Monologue]。用 [Questions] 标记题目开始。</p><pre translate="no">${h(sample)}</pre>
<h3>02 &nbsp; 复核与分流</h3><p>在质量检查页找到 The missing notebook，试填模拟稿，核对后保存。再从工作台选择 The last ferry，分别试听旁白、Nora 和 Finn，调整声线、每分钟词数和句间停顿。系统按文本中的角色分轨，输入无需录音。</p>
<h3>03 &nbsp; 合成与导出</h3><p>生成音频后，在生成队列打开成品。点击字幕定位原句，切换角色单听台词。整课按文稿顺序合成，ZIP 包含整课、角色分轨、逐句 WAV、SRT 字幕和时间轴清单。批量任务只使用已保存的版本。</p>
${data.audio.engine === "meSpeak" ?
  `<h3>浏览器语音环境</h3><p>首次试听或生成时，浏览器从公共源下载语音引擎和英语词典。教材处理与语音合成均在当前标签页完成。</p>
  <p class="sub">请在刷新或关闭页面之前下载成品。</p>
  <p><a href="https://www.npmjs.com/package/mespeak/v/2.0.2" target="_blank" rel="noopener noreferrer">meSpeak 2.0.2 · eSpeak · GPL ↗</a></p>` :
  `<h3>本机语音环境</h3><p>${h(data.audio.message)} 当前可用 ${data.audio.voices.length} 种英语声线。macOS 需安装英语系统声音并支持 say 和 afconvert，Windows 需 System.Speech 英语语音包，Linux 可安装 espeak-ng。安装后重新启动服务。</p>
<p class="sub">文件解析与合成都在本机完成。工作区保留导入的听力片段、编辑稿和生成记录。重新启动可继续使用。首次运行加 --empty 可从新库开始。</p>`}${btn("page", "试用教材提取", "primary", "import")}</article>`;
}
