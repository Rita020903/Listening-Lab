/* The guide only moves focus. Each change to the sample workspace is a user action. */
(() => {
  "use strict";
  const copy = {
    "en": {
      "title": "Same lesson title, different scripts. Which one will play?",
      "steps": [
        [
          "Compare editions",
          "Search for “At the library” in Voice studio. Compare Harbor 7 and Meadow 7 with View source."
        ],
        [
          "Route the voices",
          "Choose one edition. Assign each speaker a voice and preview a line before generating audio."
        ],
        [
          "Listen to one speaker",
          "In Audio queue, open Play recording. Select a speaker and use a caption to jump to that line."
        ]
      ],
      "locate": "Locate the lesson search"
    },
    "zh": {
      "title": "两本教材有同名课文，生成的音频会读哪一篇？",
      "steps": [
        [
          "核对版本",
          "在「配音工作台」搜索 At the library。点「查看原文」，比较 Harbor 7 和 Meadow 7。"
        ],
        [
          "分配声线",
          "选定一个版本，为各角色分配声线，试听一句再生成音频。"
        ],
        [
          "单听角色",
          "在「生成队列」点「试听成品」。切到单个角色，点击字幕跳到对应台词。"
        ]
      ],
      "locate": "定位课文搜索"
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
  tour.append(summary, steps);
  document.querySelector("main").prepend(tour);

  function translate() {
    const english = window.Lang?.en !== false;
    const content = english ? copy.en : copy.zh;
    label.textContent = english ? "60-second tour" : "60 秒上手";
    title.textContent = content.title;
    Array.from(steps.children).forEach((item, i) => {
      const [heading, instruction] = content.steps[i];
      item.children[0].textContent = heading;
      item.children[1].textContent = instruction;
    });
    locate.textContent = content.locate + " ↓";
  }
  window.addEventListener("langchange", translate);
  translate();

  locate.addEventListener("click", () => {
    const target = document.querySelector("#query");
    if (!target) return;
    target.classList.add("demo-spotlight");
    target.addEventListener("blur", () => target.classList.remove("demo-spotlight"), { once: true });
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "center", inline: "nearest" });
  });
})();
