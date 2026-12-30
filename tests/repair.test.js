/* Optional end-to-end action test with a minimal DOM and real local voices.
   Run from the repository root. No server or installed npm packages needed. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {spawn} = require("node:child_process");
const {createInterface} = require("node:readline");
const python = spawn("python3", ["-B", "-u", "-c", `
import json, sys
from demo.dispatch import initialize, dispatch
initialize("listening")
for line in sys.stdin:
    print(dispatch(*json.loads(line)))
`], {stdio:["pipe","pipe","inherit"]});
const lines = createInterface({input:python.stdout})[Symbol.asyncIterator]();
const manifests = [], clips = [];
global.request = async (path, body, binary) => {
  const encoded = body ? Buffer.from(JSON.stringify(body)).toString("base64") : "";
  python.stdin.write(JSON.stringify([body ? "POST" : "GET", "/api/"+path, encoded])+"\n");
  const reply = JSON.parse((await lines.next()).value);
  const bytes = Buffer.from(reply.body, "base64");
  assert.ok(reply.status >= 200 && reply.status < 300, bytes.toString("utf8", 0, 180));
  if (binary) {
    assert.equal(bytes.toString("utf8", 0, 4), "RIFF");
    clips.push(bytes);
    return new Blob([bytes]);
  }
  const value = JSON.parse(bytes);
  if (path.endsWith("manifest.json")) manifests.push(value);
  return value;
};
const handlers = {};
const card = {
  addEventListener: (name, fn) => handlers[name] = fn, setAttribute() {},
  querySelectorAll: () => [], focus() {}, prepend() {},
};
global.location = {search: "?case=H05"};
global.document = {createElement:()=>card,body:{classList:{add(){},remove(){}}}};
global.window = {Lang:{en:true,t:s=>s}, addEventListener(){}};
global.$ = () => card;
global.option = global.h = s=>s;
global.fetch = async path => ({ json:async()=> JSON.parse(fs.readFileSync(path)) });
global.reload = async () => { global.data = await request("view"); };
global.byId = id => data.lessons.find(l=>l.id===id);
global.needs = lesson => lesson.issues.length;
global.openLesson = id => { global.current = id; };
global.running = job => ["queued", "working"].includes(job.status);
async function run() {
  require("../demo/repair.js");
  for (let tick=0; tick < 100 && !global.current; tick++) await new Promise(r=>setTimeout(r,50));
  assert.ok(global.current,card.innerHTML);
  const click = () => handlers.click({target:{closest:()=>({id:"repair-render"})}});
  await click();
  assert.equal(data.jobs.length,0);
  handlers.change({target:{id:"repair-role",value:"Mia"}});
  await click();
  assert.equal(manifests.length,2,card.innerHTML);
  const [a,b] = manifests;
  assert.equal(a.id,b.id);
  assert.deepEqual([a.rev,b.rev],[1,2]);
  assert.deepEqual([a.roles.length,b.roles.length],[2,3]);
  assert.deepEqual(a.cues.map(c=>c.text),b.cues.map(c=>c.text));
  assert.deepEqual(a.cues.map(c=>c.speaker),["Narrator","Leo","Leo","Narrator"]);
  assert.deepEqual(b.cues.map(c=>c.speaker),["Narrator","Mia","Leo","Narrator"]);
  assert.deepEqual(a.cues.map((c,i)=>c.voice===b.cues[i].voice),[true,false,true,true]);
  assert.equal(clips.length,2);
  assert.ok(!clips[0].equals(clips[1]));
  assert.match(card.innerHTML,/Corrected/);
  console.log("H05",a.engine,"v1 → v2",manifests.map(m=>[m.duration,m.roles.length]),"ms, tracks");
}
run().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>python.stdin.end());
