/* meSpeak, a GPL build of eSpeak, is loaded on demand from jsDelivr.
 * Source and licensing: https://www.npmjs.com/package/mespeak/v/2.0.2
 * No textbook text, audio, or other user input is sent to the CDN. */
(() => {
  "use strict";
  const base = "https://cdn.jsdelivr.net/npm/mespeak@2.0.2/";
  let engine;
  let loading;

  async function config(path) {
    const response = await fetch(base + path, { credentials: "omit" });
    if (!response.ok) throw Error("Speech resources unavailable");
    return response.json();
  }

  async function load() {
    const [{ default: speech }, settings, us, uk] = await Promise.all([
      import(base + "+esm"),
      config("src/mespeak_config.json"),
      config("voices/en/en-us.json"),
      config("voices/en/en.json"),
    ]);
    speech.loadConfig(settings);
    speech.loadVoice(us);
    speech.loadVoice(uk);
    engine = speech;
  }

  self.beforeDemoRequest = async (path) => {
    if (engine || !/^\/api\/(render|preview)(?:\?|$)/.test(path)) return;
    try {
      loading ??= load();
      await loading;
    } catch {
      // Let the Python adapter explain the failed download to the user.
      loading = null;
    }
  };

  // The Python backend selects the variant, validates WPM and checks WAV format.
  self.listeningWav = (text, voiceId, speed) => {
    if (!engine) return null;
    const [language, variant] = voiceId.split("+");
    const voice = language === "en-us" ? "en/en-us" : "en/en";
    const wav = engine.speak(text, { voice, variant, speed, rawdata: true });
    return wav ? new Uint8Array(wav) : null;
  };
})();
