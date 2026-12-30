/* A guided edit in the same disposable library and render queue as the studio. */
(() => {
  "use strict";
  if (new URLSearchParams(location.search).get("case") !== "H05") return;
  const card = document.createElement("details");
  card.id = "repair-h05";
  card.open = true;
  card.setAttribute("translate", "no");
  $("main").prepend(card);
  document.body.classList.add("repair-focus");
  const tr = (en, zh) => window.Lang.en ? en : zh;
  let source, lesson, line, target, choice, step = "loading", failure = "";
  const takes = [];
  const jobs = [];

  function draw() {
    const setup = step === "loading" || !source;
    const busy = ["loading", "original", "corrected"].includes(step);
    const done = takes.length === 2;
    const messages = {
      loading: tr("Opening the recorded script…", "正在导入实测脚本…"),
      original: tr("1 / 2 · Rendering the original script…", "1 / 2 · 正在合成模型原稿…"),
      corrected: tr("2 / 2 · Rendering the corrected script…", "2 / 2 · 正在合成校对稿…"),
      done: tr("Listen to L04 in each take. Only its speaker changed.", "依次试听两版 L04。只改了这一句的角色。"),
      ready: choice === target ? tr("Ready. This will create two recordings in this tab.", "已核对。将在本页生成两份录音。")
        : tr("Leo is being addressed. Check the name before the colon.", "Leo 是被叫到的人。请核对冒号前的名字。"),
      error: tr("Could not finish. Check your connection and retry. ", "未能完成。请检查网络后重试。") + window.Lang.t(failure)
    };
    card.innerHTML = `<summary>H05 · The long walk · ${tr("Voice studio", "配音工作台")}</summary>
      <div class="repair-content">
        <h2>${tr("Why does Leo answer himself?", "为什么 Leo 会自问自答？")}</h2>
        <p>${tr("Check the textbook against Qwen’s saved script. The studio uses meSpeak to generate new audio here.",
          "请对照教材校正 Qwen 的实测脚本。工作台将用 meSpeak 在浏览器内重新合成。")}</p>
        ${!setup ? `<div class="repair-script">
          ${source.predicted.map((item, i) => {
            const row = source.lines.find(r => r.id === item.id);
            return `<p class="${i === line ? "repair-target" : ""}"><small>${h(row.id)}</small> ${h(row.raw)}</p>`;
          }).join("")}
        </div>
        <div class="repair-controls">
          <label>${tr("L04 · Qwen assigned Leo →", "L04 · 模型分给 Leo →")} <select id="repair-role" ${busy || takes.length ? "disabled" : ""}>
            ${source.cast.map(name => option(name, name, choice)).join("")}</select></label>
          ${done ? "" : `<button class="primary" id="repair-render" ${busy || choice !== target ? "disabled" : ""}>
            ${step === "error" ? tr("Retry","重试") : tr("Generate both takes", "合成前后两版")}</button>`}
        </div>` : ""}
        <p role="status">${h(messages[step])}</p>
        ${step === "error" && !source ? `<button id="repair-load">${tr("Retry", "重试")}</button>` : ""}
        <div class="repair-takes">${takes.map(({manifest: m, url, id}, i) => `
          <section><strong>v${m.rev} · ${i ? tr("Corrected", "校对稿") : tr("Qwen script", "模型稿")} · L04 ${h(m.cues[line].speaker)}</strong>
          <audio controls preload="metadata" aria-label="L04 · ${h(m.cues[line].speaker)}" src="${h(url)}"></audio>
          <p>${tr("Full lesson","整课")} · ${(m.duration/1000).toFixed(2)} s · ${m.roles.length} ${tr("tracks", "轨")} · ${m.roles.map(r => h(r.speaker)).join(" / ")}</p>
          <button data-take="${id}">${tr("Play full recording & export", "试听整课并导出")}</button></section>`).join("")}</div>
        <div class="repair-controls">
          <a href="./docs/study.html?lang=${window.Lang.en ? "en" : "zh"}#H05">${tr("← Recorded run", "← 返回实测页")}</a>
          <button id="repair-studio" ${busy ? "disabled" : ""}>${tr("Open full studio →", "进入完整工作台 →")}</button>
        </div></div>`;
  }

  async function load() {
    step = "loading";
    draw();
    try {
      const report = await (await fetch("./docs/qwen-local.json")).json();
      const row = report.rows.find(p => p.id === "H05");
      const turns = row.predicted.map(p => row.lines.find(l => l.id === p.id));
      line = turns.findIndex(t => t.id === "L04");
      choice = row.predicted[line].role;
      target = turns[line].role;
      const raw = [row.lines[0].raw, "[Listening]", ...turns.map((t, i) => row.predicted[i].role + ": " + t.text)].join("\n");
      const batch = await request("import", {edition: row.edition + " · H05 Qwen", raw});
      await reload();
      lesson = byId(batch.added[0]) || data.lessons.find(l => l.edition === row.edition + " · H05 Qwen");
      if (!lesson || needs(lesson) || lesson.rev !== 1) throw Error("H05");
      source = row;
      openLesson(lesson.id);
      step = "ready";
    } catch (err) {
      failure = err.message;
      step = "error";
    }
    draw();
  }

  async function take(index) {
    if (takes[index]) return;
    step = index ? "corrected" : "original";
    draw();
    if (!jobs[index]) {
      jobs[index] = (await request("render", {items: [{id: lesson.id, rev: lesson.rev}]})).ids[0];
    }
    const id = jobs[index];
    while (true) {
      const job = (await request("jobs")).find(j => j.id === id);
      if (job?.status === "ready") break;
      if (!job || !running(job)) {
        jobs[index] = null;
        throw Error(job?.error || "H05");
      }
      await new Promise(resolve => setTimeout(resolve, 140));
    }
    const manifest = await request("file?id=" + id + "&file=manifest.json");
    const clip = await request("file?id=" + id + "&file=" + encodeURIComponent(manifest.cues[line].file), undefined, true);
    takes.push({manifest, id, url: URL.createObjectURL(clip)});
  }

  async function compare() {
    if (choice !== target || !["ready", "error"].includes(step)) return;
    try {
      await take(0);
      if (lesson.rev === 1) {
        const lines = lesson.lines.map((item, i) => i === line ? {...item, speaker: choice} : item);
        const used = new Set(Object.values(lesson.routes).map(r => r.voice));
        const voice = data.audio.voices.find(v => !used.has(v.id));
        const routes = {...lesson.routes, [choice]: {voice: voice.id, wpm: lesson.routes[lesson.lines[line].speaker].wpm}};
        lesson = await request("save", {id: lesson.id, rev: lesson.rev, lines, routes, gap: lesson.gap, confirmed: true});
      }
      await take(1);
      await reload();
      step = "done";
    } catch (err) {
      failure = err.message;
      step = "error";
    }
    draw();
  }

  card.addEventListener("change", event => {
    if (event.target.id !== "repair-role") return;
    choice = event.target.value;
    draw();
    $("#repair-role").focus();
  });
  function pause(except) {
    for (const clip of card.querySelectorAll("audio")) if (clip !== except) clip.pause();
  }
  card.addEventListener("play", event => { stopPreview(); pause(event.target); }, true);
  card.addEventListener("toggle", () => { if (!card.open) pause(); });
  card.addEventListener("click", async event => {
    if (event.target.tagName === "SUMMARY" && document.body.classList.contains("repair-focus")) {
      event.preventDefault();
      return;
    }
    const button = event.target.closest("button");
    if (!button || button.disabled) return;
    if (button.id === "repair-load") return load();
    if (button.id === "repair-render") return compare();
    pause();
    if (button.dataset.take) return result(button.dataset.take).catch(err => toast(err.message));
    if (button.id === "repair-studio") {
      card.open = false;
      document.body.classList.remove("repair-focus");
      if (lesson) openLesson(lesson.id);
    }
  });
  window.addEventListener("langchange", draw);
  load();
})();
