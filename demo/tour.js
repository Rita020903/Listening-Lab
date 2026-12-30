/* The guide only moves focus. Each change to the sample workspace is a user action. */
(() => {
  "use strict";
  const copy = {
    "en": {
      "title": "Same lesson title, different scripts. Which one will play?",
      "steps": [
        [
          "Hear the dialogue",
          "Use Play all to hear Mia and Leo in turn. Select a numbered clip to replay one line."
        ],
        [
          "Switch editions",
          "Select Meadow 7 to hear Jo and Pat. Try a different voice under Voice routing."
        ],
        [
          "Listen to one speaker",
          "Generate audio, then open Play recording in Audio queue. Select a speaker and click a caption."
        ]
      ],
      "locate": "Locate Play all"
    },
    "zh": {
      "title": "两本教材有同名课文，生成的音频会读哪一篇？",
      "steps": [
        [
          "听一遍对话",
          "点「连播台词」听 Mia 和 Leo 的对话。点角色轨道上的编号，单独听一句。"
        ],
        [
          "切换教材版本",
          "切到同名课文 Meadow 7，听听 Jo 和 Pat 的对话。在「语音分流」里试试其他声线。"
        ],
        [
          "单听角色",
          "生成音频后，在「生成队列」点「试听成品」。选一个角色，点字幕跳到对应台词。"
        ]
      ],
      "locate": "定位「连播台词」"
    }
  };
  const tour = document.createElement("details");
  tour.id = "demo-tour";
  tour.setAttribute("translate", "no");
  tour.open = new URLSearchParams(location.search).get("tour") === "1";

  const summary = document.createElement("summary");
  const label = document.createElement("span");
  const title = document.createElement("span");
  summary.append(label, title);
  const steps = document.createElement("ol");
  for (let i = 0; i < copy.en.steps.length; i++) {
    const item = document.createElement("li");
    item.append(document.createElement("strong"), document.createElement("span"));
    steps.append(item);
  }
  const locate = document.createElement("button");
  locate.type = "button";
  steps.firstElementChild.append(locate);
  locate.className = "tour-locate";
  const controls = document.createElement("div");
  controls.className = "tour-nav";
  const more = document.createElement("button");
  const next = document.createElement("button");
  more.type = next.type = "button";
  next.className = "tour-advance";
  controls.append(next, more);
  tour.append(summary, steps, controls);
  let current = 0;
  let expanded = false;
  function goToStep(index) {
    current = index;
    expanded = false;
    translate();
  }
  next.addEventListener("click", () => goToStep((current + 1) % steps.children.length));
  more.addEventListener("click", () => {
    expanded = !expanded;
    translate();
  });
  const study = document.createElement("a");
  study.id = "study-link";
  study.setAttribute("translate", "no");
  document.querySelector("main").prepend(tour, study);

  function translate() {
    const english = window.Lang?.en !== false;
    const content = english ? copy.en : copy.zh;
    study.href = "./docs/study.html?lang=" + (english ? "en" : "zh");
    study.textContent = english ? "What did Qwen skip or give to the wrong voice? →" : "Qwen 漏读了哪句，又把哪句分错了角色？ →";
    label.textContent = english ? "60-second tour" : "60 秒上手";
    title.textContent = content.title;
    Array.from(steps.children).forEach((item, i) => {
      item.classList.toggle("tour-current", current === i);
      item.dataset.guideNumber = String(i + 1).padStart(2, "0");
      const [heading, instruction] = content.steps[i];
      item.children[0].textContent = heading;
      item.children[1].textContent = instruction;
    });
    locate.textContent = content.locate + " ↓";
    tour.classList.toggle("tour-all", expanded);
    more.setAttribute("aria-expanded", String(expanded));
    more.textContent = english ? (expanded ? "One step" : "All steps") : (expanded ? "单步查看" : "查看全部");
    const last = current === steps.children.length - 1;
    next.textContent = (current + 1) + " / " + steps.children.length + "  " +
      (english ? (last ? "First step" : "Next step") : (last ? "回到第一步" : "下一步")) + " →";
  }
  document.addEventListener("click", event => {
    if (!tour.open || expanded) return;
    const action = event.target.closest("button[data-act]")?.dataset.act;
    if (action === "rehearse" && current === 0) goToStep(1);
    if (action === "choose" && current < 2) goToStep(2);
  });
  window.addEventListener("langchange", translate);
  translate();

  locate.addEventListener("click", () => {
    const target = document.querySelector("#playAll:enabled");
    if (!target) return;
    target.classList.add("demo-spotlight");
    target.addEventListener("blur", () => target.classList.remove("demo-spotlight"), { once: true });
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "center", inline: "nearest" });
  });
})();
