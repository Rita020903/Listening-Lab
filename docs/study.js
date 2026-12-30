"use strict";

const get = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const zh = params.get("lang") === "zh";
const lang = zh ? "zh" : "en";
const t = (en, cn) => zh ? cn : en;
const esc = s => String(s ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[c]);

const titles = {
  all: t("All pages","全部页面"), missed: t("Missed lines","漏提取"),
  extra: t("Extra lines","误收"), role: t("Wrong speaker","分错角色"),
  invalid: t("Invalid role","角色无效"),
  exact: t("Exact plan","整页一致")
};
const issues = {
  library: t("Shared title", "同名课文"), direction: t("Classroom instructions", "课堂指令"),
  repeat: t("Repeated lines", "重复台词"), handoff: t("Speaker changes", "角色交接"),
  narration: t("Narration", "旁白"), continuation: t("Continued speech", "跨行台词"),
  initials: t("Initials", "姓名缩写"), empty: t("No script", "空稿")
};
const passes = (row, key) => key === "all" ||
  row.scores[key === "role" ? "wrong" : key] > 0;
let result = Object.hasOwn(titles, params.get("result")) ? params.get("result") : "all";
let edition = params.get("edition") || "";
let rows, audio, filtered, current;
const versions = new Map([["", t("All editions","全部版本")]]);
const fields = [t("Reference","参考"), t("Extracted","提取"), t("Role test","分流")];
const blank = t("(empty answer)", "（空输出）");

function init(data) {
  rows = data.rows;
  for (const item of rows) versions.set(item.id[0], item.edition);
  if (!versions.has(edition)) edition = "";
  const s = data.summary, a = audio.summary.predicted;
  const score = (value,label) => `<div><strong>${value}</strong>${label}</div>`;
  get("intro").innerHTML = `
    <h1>${t("Which lines made it into the recording?", "学生最后听到了哪几句？")}</h1>
    <p>${t("Qwen2.5-1.5B selected lines and assigned roles on fictional textbook pages. A separate speech engine rendered the scripts locally.",
      "用 Qwen2.5-1.5B 从模拟教材中提取台词、分配角色，再用本机语音引擎生成音频。以下是离线实测记录。")}</p>
    <div class="stats">
      ${score(s.found+" / "+s.gold, t("Spoken lines found","提取到的应读台词"))}
      ${score(s.routed+" / "+s.gold, t("Correct roles in isolation","独立分流正确的台词"))}
      ${score(s.exact+" / "+s.pages, t("Exact plans incl. empty pages","整页计划一致，含空稿"))}
      ${score(a.exact+" / "+a.rendered, t("Matching scripts among WAVs","已生成录音中脚本一致"))}
    </div>`;
  get("edition").innerHTML = [...versions].map(([k,v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("");
  get("edition").value = edition;
  get("legend").textContent = t("Filters count pages. A page may have more than one error. Role checks cover all reference lines, including missed ones.",
    "筛选按页计数，每页可有多种错误。分流统计覆盖全部应读台词，含漏提取的行。");
  get("work").hidden = false;
  get("work").setAttribute("aria-label", t("Page review", "逐页复核"));
  get("edition").setAttribute("aria-label", t("Edition", "教材版本"));
  get("lesson").setAttribute("aria-label", t("Page", "选择教材页"));
  get("results").setAttribute("aria-label", t("Pages by outcome", "按结果筛选教材页"));
  get("prev").setAttribute("aria-label", t("Previous page", "上一页"));
  get("next").setAttribute("aria-label", t("Next page", "下一页"));
  get("models").textContent = t("Inspect Qwen’s raw replies","查看 Qwen 原始回答");

  get("edition").onchange = e => { edition = e.target.value; choose(); };
  get("results").onclick = e => {
    const key = e.target.closest("button")?.dataset.key;
    if (key) { result = key; choose(); get("results").querySelector('[aria-pressed="true"]').focus(); }
  };
  get("lesson").onchange = e => show(e.target.value);
  get("prev").onclick = () => show(filtered[filtered.indexOf(current) - 1].id);
  get("next").onclick = () => show(filtered[filtered.indexOf(current) + 1].id);
  get("tapes").onclick = e => {
    const which = e.target.closest("button")?.dataset.track;
    if (which) preview(which);
  };
  window.addEventListener("hashchange", () => choose(location.hash.slice(1)));
  choose(location.hash.slice(1));
}

function choose(id) {
  const group = rows.filter(r => r.id.startsWith(edition));
  const counts = Object.keys(titles).map(k => [k, group.filter(r => passes(r,k)).length]);
  if (!group.some(r => passes(r, result))) result = "all";
  filtered = group.filter(r => passes(r,result));
  get("results").innerHTML = counts.map(([key,n]) =>
    `<button data-key="${key}" aria-pressed="${result === key}" ${n ? "" : "disabled"}>${titles[key]} · ${n}</button>`).join("");
  get("lesson").innerHTML = filtered.map(r =>
    `<option value="${esc(r.id)}">${esc(r.id)} · ${esc(r.edition)} · ${esc(r.title)}</option>`).join("");
  const highlights = {all:"H05", missed:"O06", extra:"H08", role:"H05", invalid:"H06"};
  const start = filtered.find(r => r.id === id) || filtered.find(r => r.id === highlights[result]) || filtered[0];
  show(start.id);
}

function show(id) {
  stop();
  current = filtered.find(r => r.id === id);
  const i = filtered.indexOf(current);
  get("index").textContent = `${i + 1} / ${filtered.length}`;
  get("prev").disabled = i === 0;
  get("next").disabled = i === filtered.length - 1;
  get("lesson").value = id;
  const link = language => {
    const q = new URLSearchParams({lang:language});
    if (result !== "all") q.set("result",result);
    if (edition) q.set("edition",edition);
    return "?" + q + "#" + encodeURIComponent(id);
  };
  history.replaceState(null,"",link(lang));
  get("lang").href = link(zh ? "en" : "zh");
  const s = current.scores;
  const notes = [
    [s.missed,t("missed","漏提取")], [s.extra,t("extra","误收")],
    [s.wrong,t("wrong role","错角色")], [s.invalid,t("unparsed role","角色无效")]
  ].filter(([n]) => n).map(([n,label]) => zh ? label + " " + n : n + " " + label);
  get("page").innerHTML = `
    <div class="title"><h2>${issues[current.category]}</h2>
      <small aria-live="polite">${esc(id)} · ${notes.join(" · ") || t("Exact plan","计划一致")}</small>
    </div>
    ${id === "H05" ? `<a class="fix" href="../?lang=${lang}&amp;case=H05">${t("Fix L04 in the studio and compare both takes →", "到工作台改正 L04 并试听前后两版 →")}</a>` : ""}
    <table>
      <thead><tr><th>ID</th><th>${t("Original page","教材原文")}</th>${fields.map(v => `<th>${v}</th>`).join("")}</tr></thead>
      <tbody>${current.lines.map(lineHTML).join("")}</tbody>
    </table>
    <p class="hint">${t("The role test covers every candidate line, even if extraction skipped it. Only selected lines with a valid role go to speech.",
      "分流单独测试每个备选行，包括提取时跳过的行。仅选中且角色有效的行会进入合成。")}</p>`;
  get("raw").innerHTML = `
    <b>${t("Line selection","提取行号")}</b><pre>${esc(current.extraction || blank)}</pre>
    ${current.noise?.length ? `<p>${t("Ignored IDs","忽略的编号")} · ${esc(current.noise.join(", "))}</p>` : ""}
    <b>${t("Role replies","分流回答")}</b><pre>${current.lines.filter(l => l.answer != null)
      .map(l => esc(l.id + "  " + (l.answer || blank))).join("\n") || "—"}</pre>
    <div class="notes"><a href="qwen-local.json">Qwen JSON ↗</a><a href="audio-local.json">${t("Audio","音频")} JSON ↗</a></div>`;
  const record = audio.rows.find(r => r.id === id);
  get("tapes").innerHTML = `<h2>${t("Recorded plans","实测音轨")}</h2>
    <p class="hint">${esc(audio.engine)} · ${audio.rate.toLocaleString(lang)} Hz · ${audio.wpm} WPM</p>
    ${tape("reference",record.reference)}${tape("predicted",record.predicted)}
    <p class="observation">${esc(observation(current))}</p>
    <p class="hint">${t("WAV checks cover non-silence, timing and role tracks. Pronunciation was not scored.",
      "WAV 验收检查有声、时间轴与分轨。未评估发音。")}</p>`;
  updateVoices();
}

function observation(page) {
  if (page.id === "H05") return t(
    "At 2.415 s Mia calls Leo by name. Qwen gave him her line and his own reply. The recordings differ by only 11 ms, but Mia’s track is missing.",
    "第 2.415 秒，Mia 叫了 Leo 的名字。Qwen 把这句和接下来的回答都交给了 Leo。两份录音只差 11 毫秒，Mia 的声轨却消失了。");
  if (page.scores.exact && page.scores.extra) return t("A stray line had no valid role. It dropped out before synthesis, so the final script matches.",
    "多选的一行没有有效角色，合成前被过滤，最终脚本与参考稿一致。");
  if (page.scores.exact) return page.scores.gold
    ? t("Both scripts agree on every line and role.","两份脚本的台词、顺序和角色完全一致。")
    : t("No dialogue expected or recorded.","空稿正确留空，未合成。");
  const l = page.lines.find(line => line.role !== (line.selected ? line.route : null));
  if (!page.predicted.length && page.scores.gold) return t("No lines reached the recording. Check the missed lines against the separate role test.",
    "本页有台词，却一条也没能进入合成。可对照漏提取的台词查看独立分流结果。");
  if (!l.role) return t(`The recording adds ${l.id} in ${l.route}’s voice. It falls outside the script.`,
    `${l.id} 不是台词，却进了 ${l.route} 的音轨。`);
  if (!l.selected) return t(`Extraction skipped ${l.id}, so ${l.role}’s line is missing from the recording.`,
    `提取时漏掉了 ${l.id}，录音里少了 ${l.role} 的这句台词。`);
  if (!l.route) return t(`${l.id} was selected, but its role reply was invalid. The line never reached the recording.`,
    `${l.id} 已提取，但角色输出无效，没能进入录音。`);
  return t(`${l.id} belongs to ${l.role}. The recording gives it to ${l.route}.`,
    `${l.id} 是 ${l.role} 的台词，录音却交给了 ${l.route}。`);
}

function lineHTML(l) {
  const cell = (i,value,bad) => `<td data-label="${fields[i]}" class="${bad ? "bad" : ""}">${esc(value)}</td>`;
  const isSpeech = Boolean(l.role);
  const mark = l.selected ? (isSpeech ? t("Yes","选中") : t("Extra","误收"))
    : (isSpeech ? t("Miss","漏提取") : t("No","跳过"));
  return `<tr class="${l.text ? "" : "quiet"}" data-id="${esc(l.id)}">
    <td>${esc(l.id)}</td><td>${esc(l.raw)}</td>
    ${cell(0, l.role || "—")}
    ${cell(1, l.text ? mark : "—", isSpeech !== l.selected)}
    ${cell(2, l.route || (l.answer != null ? t("Invalid","无效") : "—"), isSpeech && l.role !== l.route)}
  </tr>`;
}

function tape(which,track) {
  const label = which === "reference" ? t("Reference", "参考稿") : t("Qwen plan","Qwen 计划");
  const count = track.clips.length;
  return `<div class="tape">
    <div class="title"><strong>${label}</strong>
      ${count ? `<button data-track="${which}" aria-pressed="false" aria-label="${label} · ${playLabel}">${playLabel}</button>` : ""}
    </div>
    ${count ? `<div class="band">${track.clips.map(c =>
      `<span data-id="${esc(c.id)}" data-color="${current.cast.indexOf(c.role) % 4}">${esc(c.id)} · ${esc(c.role)}</span>`).join("")}</div>
    <small>${(track.duration_ms/1000).toFixed(3)} s · ${zh ? count + " 句 · " + track.tracks + " 轨" : count + (count === 1 ? " line" : " lines") + " · " + track.tracks + (track.tracks === 1 ? " track" : " tracks")}</small>`
    : `<p>${t("Empty plan · no audio","无台词，未生成音频")}</p>`}
  </div>`;
}

// Optional preview uses installed voices only. Scores and timings come from the recorded run.
let synth;
try { synth = window.speechSynthesis; } catch { /* Restricted browser. */ }
const playLabel = t("▶ Preview","▶ 试听");
let voices = [], playing;
function updateVoices() {
  if (!current) return;
  try {
    voices = synth?.getVoices().filter(v => v.localService && /^en([-_]|$)/i.test(v.lang)) || [];
  } catch { voices = []; }
  document.querySelectorAll("[data-track]").forEach(b => b.disabled = !voices.length && b !== playing?.button);
  get("voices").textContent = voices.length
    ? t("Preview uses this browser’s local English voices. Original recordings stay offline. ",
      "试听使用浏览器本地英语声线，实测原声仅保存在本机。") +
      (voices.length < current.cast.length ? t("Some roles share a voice.","部分角色共用声音。") : "")
    : t("No local English voice detected for preview. Recorded timings are shown above.",
      "未检测到可试听的本地英语声线，仍可查看上方的实测记录。");
}

function stop(message = "") {
  const active = playing;
  playing = null;
  if (active) {
    clearTimeout(active.timer);
    active.button.textContent = playLabel;
    active.button.setAttribute("aria-label",active.button.dataset.label);
    active.button.setAttribute("aria-pressed","false");
    document.querySelectorAll(".speaking").forEach(n => n.classList.remove("speaking"));
    try { synth.cancel(); } catch { /* Device already unavailable. */ }
  }
  get("status").textContent = message;
}

function preview(which) {
  const repeat = playing?.which === which;
  stop();
  if (repeat || !voices.length) return;
  const lines = which === "reference" ? current.lines.filter(l => l.role) : current.predicted;
  const button = document.querySelector('[data-track="' + which + '"]');
  const session = playing = {which,button,voices};
  button.dataset.label = button.getAttribute("aria-label");
  button.textContent = t("■ Stop","■ 停止");
  button.setAttribute("aria-label",button.textContent);
  button.setAttribute("aria-pressed","true");
  const fail = () => {
    if (session === playing) stop(t("This voice could not play. Try a different browser.","当前声线无法播放，请换浏览器重试。"));
  };
  const speak = i => {
    if (session !== playing) return;
    clearTimeout(session.timer);
    if (!lines[i]) return stop();
    const {id,role} = lines[i];
    const text = current.lines.find(l => l.id === id).text;
    const n = current.cast.indexOf(role);
    document.querySelectorAll("[data-id]").forEach(node =>
      node.classList.toggle("speaking", node.dataset.id === id &&
        (!node.closest(".tape") || button.closest(".tape").contains(node))));
    get("status").textContent = `${id} · ${role} — ${text}`;
    try {
      const speech = session.speech = new SpeechSynthesisUtterance(text);
      speech.voice = session.voices[n % session.voices.length];
      speech.lang = speech.voice.lang;
      speech.onend = () => speak(i+1);
      speech.onerror = fail;
      session.timer = setTimeout(fail, 20000);
      synth.speak(speech);
    } catch { fail(); }
  };
  speak(0);
}

async function read(name) {
  const response = await fetch(name + "-local.json");
  if (!response.ok) throw new Error(name);
  return response.json();
}

document.documentElement.lang = zh ? "zh-CN" : "en";
document.title = "Listening Lab · " + t("Qwen replay","Qwen 评测回放");
get("brand").href = get("demo").href = "../?lang=" + lang;
if (zh) {
  get("demo").textContent = "工作台";
  get("report").textContent = "报告 ↗";
  get("report").href += "#中文";
  Object.assign(get("lang"),{lang:"en",textContent:"EN",href:"?lang=en"});
  get("intro").textContent = "正在读取本机实测记录…";
}
window.addEventListener("pagehide", () => stop());
document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
synth?.addEventListener?.("voiceschanged", updateVoices);
Promise.all([read("qwen"), read("audio")]).then(([model, sound]) => {
  audio = sound;
  init(model);
}).catch(() => {
  get("work").hidden = true;
  get("intro").textContent = t("Could not load the recorded study. Retry over HTTP or open the report.",
    "无法读取评测，请通过 HTTP 服务重试，或打开报告。");
});
