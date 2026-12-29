"use strict";
const panel = $("#panel");
let noticeTimer,
  pollTimer,
  player = null,
  sourceUrl = "",
  playNo = 0,
  previewTimer,
  viewSeq = 0,
  jobSeq = 0;
function toast(message) {
  clearTimeout(noticeTimer);
  const target = panel.open ? $("#dialogNote") : $("#notice");
  target.hidden = false;
  target.textContent = message;
  target.setAttribute("role", "alert");
  noticeTimer = setTimeout(() => (target.hidden = true), 4600);
}
async function request(path, body, blob = false) {
  let res;
  let loading;
  if (data?.audio?.engine === "meSpeak" && ["preview", "render"].includes(path)) {
    loading = setTimeout(() => toast("正在加载浏览器语音引擎，请稍候。"), 550);
  }
  try {
    res = await fetch(
      "/api/" + path,
      body === undefined
        ? {}
        : {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-Listening": "1" },
            body: JSON.stringify(body),
          },
    );
  } catch {
    throw Error("本机连接中断，请确认 Python 服务已启动。");
  } finally {
    clearTimeout(loading);
  }
  if (!res.ok) throw Error((await res.json().catch(() => null))?.error || "请求失败，请重试。");
  return blob ? res.blob() : res.json();
}
async function reload() {
  const seq = ++viewSeq;
  const next = await request("view");
  if (seq !== viewSeq) return;
  ++jobSeq;
  data = next;
  for (const [id, d] of drafts) if (byId(id)?.rev !== d.rev) drafts.delete(id);
  paint();
  schedule();
}
function schedule() {
  clearTimeout(pollTimer);
  if (data.jobs.some(running))
    pollTimer = setTimeout(
      () =>
        poll().catch((e) => {
          toast(e.message);
          schedule();
        }),
      1000,
    );
}
async function poll() {
  const seq = ++jobSeq;
  const jobs = await request("jobs");
  if (seq !== jobSeq) return;
  data.jobs = jobs;
  if (page === "queue") $("#view").innerHTML = queue();
  if (page === "studio") {
    if (filters.state && !visible().some(l => l.id === selected)) {
      stopPreview();
      drawList();
      voiceNote();
    } else {
      drawOptions();
      if ($("#controls")) $("#controls").innerHTML = renderControls(byId(selected));
    }
  }
  schedule();
}
function switchPage(key) {
  stopPreview();
  page = key;
  paint();
  window.scrollTo(0, 0);
  if (page === "queue") poll().catch((e) => toast(e.message));
}
function openLesson(id) {
  filters = defaults();
  selected = id;
  switchPage("studio");
}
function show(title, body) {
  stopPreview();
  $("#notice").hidden = true;
  panel.innerHTML = `<div class="modalTitle"><h2 id="modalTitle">${h(title)}</h2><button aria-label="关闭" data-act="close">${icon("close", 18)}</button></div><div class="pad">${body}</div><div role="status" id="dialogNote" hidden></div>`;
  if (!panel.open) panel.showModal();
  panel.scrollTop = 0;
}
panel.addEventListener("close", () => {
  panel.querySelector("audio")?.pause();
  panel.innerHTML = "";
});
function showSource(l) {
  show(
    l.title,
    `<small>${h(l.edition)} · ${h(l.unit)} · 导入时的原稿</small><pre translate="no">${h(l.source)}</pre><h3>已跳过的辅助文本 · ${l.ignored.length} 行</h3><pre translate="no">${l.ignored.map(h).join("\n") || "无"}</pre><h3>当前台词 · v${l.rev}</h3><pre translate="no">${h(scriptOf(l)) || "待补录"}</pre>${btn("edit", "编辑台词", "", l.id, "edit")}`,
  );
}
const scriptOf = (l) => l.lines.map((x) => x.speaker + ": " + x.text).join("\n");
function edit(l) {
  show(
    needs(l) ? "校对与补录" : "编辑台词",
    `<h3>${h(l.title)}</h3><small>${h(l.edition)} · ${h(l.unit)} · v${l.rev}</small>
${needs(l) ? `<p class="warning">${l.issues.map(h).join("<br>")}</p><pre translate="no">${h(l.source)}</pre>` : `<details><summary>查看导入原文</summary><pre translate="no">${h(l.source)}</pre></details>`}
${l.review_lines?.length ? `<p>要朗读的句子可以按原顺序恢复。课堂指令请保留在原稿中。</p>
${l.review_lines.map((x,i) => `<div class="row between entry"><span translate="no">#${x.number} · ${h(x.text)}</span>
${btn("restoreLine", "恢复为台词", "", i)}</div>`).join("")}` : ""}
<div class="row between"><label for="script">每行一条英文台词</label>${l.demo && l.id === "L007" && !l.lines.length ? btn("repair", "填入模拟稿", "link") : ""}</div>
<textarea id="script" rows="8" placeholder="Mia: Where are we meeting?&#10;Leo: At the library.">${h(scriptOf(l))}</textarea>
<small>按行顺序朗读。最多 60 行、10 位角色。已有角色沿用当前工作台设置，新角色自动分配声线。</small>
${needs(l) ? '<label class="confirm"><input id="confirmed" type="checkbox"> 我已核对原文，确认台词完整且没有混入题目。</label>' : ""}
<div class="row footer">${btn("close", "取消")}${btn("commitEdit", "保存文稿", "primary", l.id)}</div>`,
  );
  if (l.review_lines?.length) bindRestores(l);
}
function bindRestores(l) {
  const editor = $("#script");
  const chosen = new Set();
  function draftText() {
    const lines = l.lines.slice();
    // Insert back to front to preserve positions when multiple lines were held.
    for (let i = l.review_lines.length - 1; i >= 0; i--) {
      if (chosen.has(i)) lines.splice(l.review_lines[i].position, 0, l.review_lines[i]);
    }
    return scriptOf({ lines });
  }
  for (const button of panel.querySelectorAll('[data-act="restoreLine"]')) {
    button.addEventListener("click", () => {
      // Never overwrite a human edit or guess the position in a different draft.
      if (editor.value !== draftText()) return toast("文稿已手动修改，请对照原文补录。");
      const index = Number(button.dataset.key);
      if (chosen.has(index)) chosen.delete(index);
      else chosen.add(index);
      editor.value = draftText();
      button.textContent = chosen.has(index) ? "撤销恢复" : "恢复为台词";
      $("#confirmed").checked = false;
      editor.focus();
    });
  }
}
function fromScript() {
  return $("#script")
    .value.split("\n")
    .filter((s) => s.trim())
    .map((s, i) => {
      const match = s.match(/^([^:：]+)[:：](.+)$/);
      if (!match) throw Error("第 " + (i + 1) + " 行请填写角色名、冒号和台词。");
      return { speaker: match[1].normalize("NFKC").trim().replace(/\s+/g, " "), text: match[2].trim() };
    });
}
function remember() {
  const l = byId(selected);
  if (!l || !$("#routing")) return;
  const values = $$("[data-role]").map((el, i) => [
    speakers(l)[i],
    { voice: el.querySelector("select").value, wpm: el.querySelector("input").value || "" },
  ]);
  const d = { routes: Object.fromEntries(values), gap: $("#gap").value, rev: l.rev };
  const dirty =
    +d.gap !== l.gap ||
    d.gap === "" ||
    values.some(([s, r]) => l.routes[s].voice !== r.voice || l.routes[s].wpm !== +r.wpm);
  if (dirty) drafts.set(l.id, d);
  else drafts.delete(l.id);
  $("#controls").innerHTML = renderControls(l);
  drawOptions();
  voiceNote();
}
async function saveLesson(l, edited) {
  const d = draft(l);
  if (edited && needs(l) && !$("#confirmed").checked) throw Error("请核对原文后勾选确认。");
  const lines = edited ? fromScript() : l.lines;
  const names = new Set(),
    routes = Object.create(null);
  for (const { speaker } of lines) {
    const key = speaker.normalize("NFKC").replace(/[’‘]/g, "'").toLowerCase();
    if (names.has(key)) continue;
    const r = Object.hasOwn(d.routes, speaker) ? d.routes[speaker] : null;
    routes[speaker] = {
      voice: data.audio.voices.length
        ? (r?.voice ?? data.audio.voices[names.size % data.audio.voices.length].id)
        : "",
      wpm: Number(r?.wpm ?? (speaker === "Narrator" ? 140 : 150)),
    };
    names.add(key);
  }
  if (d.gap === "") throw Error("请填写句间停顿。");
  const updated = await request("save", {
    id: l.id,
    rev: l.rev,
    lines,
    gap: Number(d.gap),
    routes,
    confirmed: edited,
  });
  data.lessons[data.lessons.indexOf(l)] = updated;
  drafts.delete(l.id);
  if (edited) {
    panel.close();
    openLesson(l.id);
  } else {
    stopPreview();
    paint();
  }
  return updated;
}
// A preview never creates a render job. Stop invalidates outstanding speech
// requests as well as the timer between lines, including on edition changes.
function stopPreview() {
  ++playNo;
  clearTimeout(previewTimer);
  if (player) {
    player.onended = player.onerror = null;
    player.pause();
    player = null;
  }
  if (sourceUrl) URL.revokeObjectURL(sourceUrl);
  sourceUrl = "";
  $$(".cue.active, .clip.active").forEach(el => el.classList.remove("active"));
  $$('[data-act="preview"][aria-pressed]').forEach(b => {
    b.removeAttribute("aria-pressed");
    if (b.classList.contains("listen")) b.innerHTML = icon("play", 15);
    else if (b.classList.contains("clip")) b.innerHTML = icon("play", 12) + pad(+b.dataset.key + 1);
  });
  const intro = $('#playAll[aria-pressed]');
  if (intro) {
    intro.removeAttribute("aria-pressed");
    intro.innerHTML = `<span>${icon("play", 24)}</span><b>连播台词</b>`;
  }
}
async function preview(b) {
  const active = b.hasAttribute("aria-pressed");
  stopPreview();
  if (active) return;
  const num = playNo, l = byId(selected), settings = draft(l);
  const all = b.id === "playAll";
  const invalid = $$("#routing input, #gap").find(input => !input.checkValidity());
  if (invalid) return invalid.reportValidity();
  b.setAttribute("aria-pressed", "true");
  if (all) b.innerHTML = `<span>${icon("stop", 24)}</span><b>停止播放</b>`;
  else if (b.classList.contains("listen")) b.innerHTML = icon("stop", 15);
  else if (b.classList.contains("clip")) b.innerHTML = icon("stop", 12) + pad(+b.dataset.key + 1);
  const audio = player = new Audio();
  function failure(err) {
    if (playNo !== num) return;
    stopPreview();
    toast(err.message || "语音合成失败，请缩短台词或更换声线。");
  }
  async function playLine(i) {
    if (playNo !== num) return;
    const cue = l.lines[i], route = settings.routes[cue.speaker];
    const blob = await request("preview", {voice:route.voice, wpm:+route.wpm, text:cue.text}, true);
    if (playNo !== num) return;
    if (sourceUrl) URL.revokeObjectURL(sourceUrl);
    sourceUrl = URL.createObjectURL(blob);
    audio.src = sourceUrl;
    const clip = $(`.clip[data-key="${i}"]`), line = $(`[data-cue="${i}"]`);
    if (!clip || !line) return stopPreview();
    clip.classList.add("active");
    line.classList.add("active");
    const scroll = $(".lanes");
    if (clip.offsetLeft + clip.offsetWidth > scroll.scrollLeft + scroll.clientWidth ||
        clip.offsetLeft < scroll.scrollLeft + $(".lane").offsetWidth) {
      scroll.scrollLeft = clip.offsetLeft - $(".lane").offsetWidth - 8;
    }
    audio.onerror = failure;
    audio.onended = () => {
      if (playNo !== num) return;
      line.classList.remove("active");
      clip.classList.remove("active");
      if (!all || i + 1 >= l.lines.length) return stopPreview();
      previewTimer = setTimeout(() => playLine(i + 1).catch(failure), Number(settings.gap));
    };
    await audio.play();
  }
  await playLine(all ? 0 : Number(b.dataset.key)).catch(failure);
}
function batch() {
  const all = page === "studio" ? visible() : data.lessons;
  if (!data.audio.voices.length) throw Error(data.audio.message);
  let checked = 0;
  show(
    "批量生成",
    `<small>使用当前筛选范围中的已保存版本，单批最多 25 课。待复核、未保存和生成中的课时会跳过。</small>
<div class="row">${btn("all", "选择前 25 个可用课时", "link")}${btn("none", "清空", "link")}</div>
${
  all
    .map((l) => {
      const skip = needs(l) || drafts.has(l.id) || currentJob(l, running);
      return `<label class="entry row"><input type="checkbox" name="lesson" value="${l.id}" ${skip ? "disabled" : !finished(l) && checked++ < 25 ? "checked" : ""}><span>${h(l.title)}<small>${h(l.edition)} · ${h(l.unit)} · v${l.rev}</small></span><span class="end">${tag(drafts.has(l.id) ? "未保存" : states[stateOf(l)])}</span></label>`;
    })
    .join("") || blank("暂无课时")
}<div class="row footer"><small id="batchCount"></small>${btn("submitBatch", "加入生成队列", "primary")}</div>`,
  );
  batchCount();
}
function batchCount() {
  const n = $$("input[name=lesson]:checked").length;
  $("#batchCount").textContent = "已选择 " + n + " 课";
  $("#panel [data-act=submitBatch]").disabled = n < 1 || n > 25;
}
async function generate(lessons) {
  const result = await request("render", { items: lessons.map(({ id, rev }) => ({ id, rev })) });
  if (panel.open) panel.close();
  switchPage("queue");
  toast("已提交 " + result.ids.length + " 课，生成完成后可试听和下载。");
}
const media = (id, file) => "/api/file?id=" + Number(id) + "&file=" + encodeURIComponent(file);
const download = (id, file, label, cls = "button") =>
  `<a class="${cls}" href="${h(media(id, file))}&amp;download=1" download>${cls === "link" ? "" : icon("download")}${h(label)}</a>`;
async function result(id) {
  const m = await request("file?id=" + Number(id) + "&file=manifest.json");
  show(
    m.title,
    `<small>${h(m.edition)} · ${h(m.unit)} · v${m.rev} · ${seconds(m.duration)} · ${m.cues.length} 句 · ${m.gap} 毫秒停顿</small>
<div class="row track"><label class="filter">试听音轨<select id="track">${option("lesson.wav", "整课音频")}${m.roles.map((r) => option(r.file, r.speaker + " · " + r.name)).join("")}</select></label><span id="roleInfo" class="sub"></span><span id="direct" class="end"></span></div>
<div id="wave" aria-hidden="true">${m.peaks.map((p) => `<i style="height:${Math.max(3, Number(p))}%"></i>`).join("")}</div>
<audio id="audio" preload="metadata" controls></audio>
<div class="row between"><h3 id="captionLabel">点击台词从该句播放</h3>${download(id, "captions.srt", "下载字幕", "link")}</div>
<div class="lines" id="cues"></div>
<div class="row footer">${download(id, "manifest.json", "时间轴 JSON", "link")}${download(id, "lesson.zip", "下载全部 ZIP", "button primary")}</div>`,
  );
  const audio = $("#audio"),
    wave = $("#wave"),
    bars = $$("#wave i");
  let cues = [];
  function track() {
    const file = $("#track").value,
      r = m.roles.find((x) => x.file === file);
    wave.hidden = !!r;
    $("#direct").innerHTML = download(id, file, "下载 WAV", "link");
    $("#roleInfo").textContent = r
      ? r.lang + " · " + r.wpm + " 词/分 · " + seconds(r.duration)
      : m.rate + " Hz · 单声道";
    let ms = 0;
    cues = m.cues
      .filter((x) => !r || x.speaker === r.speaker)
      .map((c) => {
        if (!r) return c;
        if (c.roleStart !== undefined) return { ...c, start: c.roleStart, end: c.roleEnd };
        const duration = c.end - c.start,
          start = ms;
        ms += duration + m.gap;
        return { ...c, start, end: start + duration };
      });
    $("#cues").innerHTML = cues
      .map(
        (c) =>
          `<div class="entry row"><button class="caption" data-ms="${c.start}"><small>${clock(c.start)}</small><span><strong>${h(c.speaker)}</strong> · ${h(c.name)}<br>${h(c.text)}</span></button>${download(id, c.file, "单句", "link")}</div>`,
      )
      .join("");
  }
  // The demo API lives in a worker. Native <audio> requests cannot reach
  // it, so use a revocable Blob URL there and keep server streaming locally.
  let trackURL = "", trackSeq = 0;
  function releaseTrack() {
    ++trackSeq;
    if (trackURL) URL.revokeObjectURL(trackURL);
    trackURL = "";
  }
  panel.addEventListener("close", releaseTrack, { once: true });
  async function selectTrack() {
    releaseTrack();
    audio.pause();
    const file = $("#track").value, seq = trackSeq;
    track();
    if (m.engine !== "meSpeak") {
      audio.src = media(id, file);
      return;
    }
    audio.removeAttribute("src");
    audio.load();
    const query = media(id, file).slice("/api/".length);
    try {
      const blob = await request(query, undefined, true);
      if (seq !== trackSeq || !audio.isConnected) return;
      trackURL = URL.createObjectURL(blob);
      audio.src = trackURL;
    } catch (error) {
      if (seq === trackSeq) toast(error.message);
    }
  }
  $("#track").onchange = selectTrack;
  audio.onloadedmetadata = sync;
  await selectTrack();
  $("#cues").onclick = (e) => {
    const b = e.target.closest("[data-ms]");
    if (!b) return;
    audio.currentTime = Number(b.dataset.ms) / 1000;
    audio.play().catch(() => toast("请使用播放器的播放键开始试听。"));
  };
  wave.onclick = (e) => {
    audio.currentTime =
      (((e.clientX - wave.getBoundingClientRect().left) / wave.clientWidth) * m.duration) / 1000;
  };
  function sync() {
    const t = audio.currentTime * 1000;
    $$("#cues button").forEach((b, i) =>
      b.classList.toggle("active", t >= cues[i].start && t < cues[i].end),
    );
    bars.forEach((b, i) => b.classList.toggle("played", i / bars.length < t / m.duration));
  }
  audio.ontimeupdate = sync;
}

function resetPreview() {
  parts = null;
  lastBatch = null;
  $("#parts").innerHTML = previewMarkup();
}
async function readFile(file) {
  if (file.size > 3 * 1024 * 1024) throw Error("文件超过 3 MiB，请拆分后导入。");
  const encoded = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(Error("无法读取该文件。"));
    reader.readAsDataURL(file);
  });
  const decoded = await request("decode", { name: file.name, data: encoded });
  book = { edition: file.name.replace(/\.[^.]+$/, "").slice(0, 64), raw: decoded.raw };
  parts = null;
  lastBatch = null;
  paint();
  toast("已读取正文。请核对教材版本和格式。");
}
document.addEventListener("input", (e) => {
  const el = e.target;
  if (el.id === "query") {
    filters.query = el.value;
    stopPreview();
    drawList();
    voiceNote();
  }
  if (el.closest("#routing") || el.id === "gap") {
    stopPreview();
    remember();
  }
  if (el.id === "raw" || el.id === "edition") {
    book[el.id] = el.value;
    resetPreview();
  }
});
document.addEventListener("change", (e) => {
  const el = e.target;
  if (el.id === "pool") {
    stopPreview();
    selected = el.value;
    drawList();
    voiceNote();
  }
  if (el.dataset.filter) {
    filters[el.dataset.filter] = el.value;
    stopPreview();
    paint();
  }
  if (el.id === "example" && el.value !== "") {
    if (el.value === "new") book = { edition: "Practice 1", raw: sample };
    else if (el.value === "ambiguity") book = { edition: "Practice 2", raw: monologueSample };
    else book = { ...data.examples[Number(el.value)] };
    parts = null;
    lastBatch = null;
    paint();
  }
  if (el.name === "lesson") batchCount();
  if (el.id === "file" && el.files[0]) {
    readFile(el.files[0]).catch((e) => toast(e.message));
    el.value = "";
  }
});
async function handle(b) {
  const id = b.dataset.key,
    act = b.dataset.act;
  switch (act) {
    case "page":
      return switchPage(id);
    case "close":
      return panel.close();
    case "filters":
      filtersOpen = !filtersOpen;
      b.setAttribute("aria-expanded", String(filtersOpen));
      $("#finder").hidden = !filtersOpen;
      if (filtersOpen) $("#query").focus();
      return;
    case "choose": {
      stopPreview();
      selected = id;
      drawList();
      voiceNote();
      $('.edition-tabs [aria-pressed="true"]')?.focus({preventScroll:true});
      return;
    }
    case "open":
      return openLesson(id);
    case "reset":
      stopPreview();
      filters = defaults();
      return paint();
    case "refresh":
      return reload();
    case "rehearse":
    case "preview":
      return preview(b);
    case "source":
      return showSource(byId(id));
    case "edit":
      return edit(byId(id));
    case "repair":
      $("#script").value = repair;
      return $("#script").focus();
    case "commitEdit":
      await saveLesson(byId(id), true);
      return toast("已保存文稿，可继续调整语音分流。");
    case "save":
      await saveLesson(byId(selected), false);
      return toast("已保存配音设置。");
    case "generate": {
      stopPreview();
      const lesson = byId(selected);
      return generate([drafts.has(lesson.id) ? await saveLesson(lesson, false) : lesson]);
    }
    case "retry":
      return generate([byId(id)]);
    case "batch":
      return batch();
    case "all":
    case "none":
      $$("input[name=lesson]:enabled").forEach((x, i) => (x.checked = act === "all" && i < 25));
      return batchCount();
    case "submitBatch":
      return generate($$("input[name=lesson]:checked").map((c) => byId(c.value)));
    case "cancel":
      await request("cancel", { id: +id });
      return poll();
    case "result":
      return result(id);
    case "pick":
      return $("#file").click();
    case "parse": {
      const sent = { ...book };
      const preview = await request("parse", sent);
      if (book.raw !== sent.raw || book.edition !== sent.edition || page !== "import") return;
      parts = preview.parts;
      lastBatch = null;
      $("#parts").innerHTML = previewMarkup();
      if (matchMedia("(max-width:980px)").matches) $("#parts").scrollIntoView();
      return;
    }
    case "commit": {
      if (!parts) return;
      const sent = { ...book };
      const batch = await request("import", sent);
      if (book.raw === sent.raw && book.edition === sent.edition) {
        lastBatch = batch;
        parts = null;
      }
      await reload();
      return;
    }
  }
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-act]");
  if (!b || b.disabled) return;
  const lock = [
    "commitEdit",
    "generate",
    "save",
    "submitBatch",
    "commit",
    "parse",
    "cancel",
    "retry",
    "result",
  ].includes(b.dataset.act);
  if (lock) b.disabled = true;
  try {
    await handle(b);
  } catch (err) {
    toast(err.message);
  } finally {
    if (lock && b.isConnected) b.disabled = false;
  }
});
window.addEventListener("focus", () => {
  if (data && page === "queue") poll().catch((e) => toast(e.message));
});
window.addEventListener("beforeunload", (e) => {
  if (drafts.size) {
    e.preventDefault();
    e.returnValue = "";
  }
});
reload().catch((e) => {
  $("#view").innerHTML = blank(e.message, btn("refresh", "重试"));
});
