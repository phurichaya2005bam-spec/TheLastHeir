// ใช้ textContent เท่านั้น ห้ามใช้ innerHTML เพราะชื่อผู้เล่นมาจากผู้ใช้ (กัน XSS)
const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const floorName = (floor) => (floor === 3 ? "หอคอย" : `ชั้น ${floor}`);
const floorBox = (floor) => document.querySelector(`.floor[data-floor="${floor}"]`);
const ROLE_NAMES = { guest: "แขก", butler: "พ่อบ้าน", owner: "เจ้าของ" };
let files = [];
let myFloor = 1;
let carFloor = 1;

async function api(path, options) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({ error: "คำตอบไม่ใช่ JSON" }));
  return { status: res.status, ok: res.ok, data };
}

// ---------- คฤหาสน์ ----------
function place() {
  const room = floorBox(myFloor);
  $("me").style.top = `${room.offsetTop + room.offsetHeight - $("me").offsetHeight - 6}px`;
  const stop = floorBox(carFloor);
  $("car").style.top = `${stop.offsetTop + stop.offsetHeight - $("car").offsetHeight - 10}px`;
}

async function moveCar(floor) {
  carFloor = floor;
  place();
  await wait(calm ? 0 : 1150);
}

function docButton(file) {
  const button = document.createElement("button");
  button.className = `doc${file.readable ? "" : " locked"}${file.id > 100 ? " copy" : ""}`;
  button.dataset.id = file.id;
  const icon = document.createElement("span");
  icon.className = "sheet";
  icon.textContent = file.readable ? file.id : "🔒";
  const title = document.createElement("span");
  title.textContent = file.title;
  button.append(icon, title);
  button.setAttribute("aria-label", `${file.title} หมายเลข ${file.id}${file.readable ? "" : " ล็อกอยู่"}`);
  button.addEventListener("click", () => openFile(file.id));
  return button;
}

async function refresh() {
  const [me, list] = await Promise.all([api("/api/me"), api("/api/files")]);
  if (!me.ok || !list.ok) {
    location.href = "/";
    return;
  }
  files = list.data;
  myFloor = me.data.floor;
  $("nickname").textContent = me.data.nickname;
  $("role").textContent = `${ROLE_NAMES[me.data.role]} (${me.data.role})`;
  $("floor").textContent = floorName(myFloor);
  $("intro").hidden = me.data.role !== "guest";
  for (const floor of [1, 2, 3]) {
    floorBox(floor).classList.toggle("closed", floor > myFloor);
    floorBox(floor).querySelector(".docs").replaceChildren(...files.filter((f) => f.floor === floor).map(docButton));
  }
  place();
}

async function openFile(id) {
  const { ok, data } = await api(`/api/files/${id}`);
  $("viewer-title").textContent = ok ? data.title : "⛔ เปิดไม่ได้ (403)";
  $("viewer-content").textContent = ok ? data.content : data.error;
  $("viewer").className = ok ? "paper" : "paper denied";
  document.querySelectorAll(".doc").forEach((doc) => doc.classList.toggle("active", doc.dataset.id === String(id)));
  $("viewer").scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
}

// ---------- คำสั่ง API ----------
function fill(method, path, body = "") {
  $("method").value = method;
  $("path").value = path;
  $("payload").value = body;
  $("payload").disabled = method === "GET";
}

function report(ok, verdict, text) {
  $("result").hidden = false;
  $("result").className = ok ? "good" : "bad";
  $("verdict").textContent = verdict;
  $("output").textContent = text;
}

async function submit() {
  const method = $("method").value;
  const path = $("path").value.trim();
  if (!path.startsWith("/api/")) {
    report(false, "ส่งไม่ได้", "path ต้องขึ้นต้นด้วย /api/");
    return null;
  }
  const options = { method };
  if (method !== "GET") {
    options.headers = { "Content-Type": "application/json" };
    options.body = $("payload").value;
  }
  $("send").disabled = true;
  try {
    const answer = await api(path, options);
    report(answer.ok, answer.ok ? `✅ สำเร็จ (${answer.status})` : `⛔ ถูกปฏิเสธ (${answer.status})`, JSON.stringify(answer.data, null, 2));
    if (answer.ok && path === "/api/lift") {
      const source = files.find((f) => f.id === JSON.parse(options.body).file_id);
      $("mansion").scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
      await moveCar(source.floor);
      $("cargo").hidden = false;
      await moveCar(answer.data.floor);
      $("cargo").hidden = true;
    }
    if (method !== "GET") await refresh();
    return answer;
  } catch {
    report(false, "ติดต่อเซิร์ฟเวอร์ไม่ได้", "ตรวจว่าเซิร์ฟเวอร์ยังเปิดอยู่");
    return null;
  } finally {
    $("send").disabled = false;
  }
}

$("templates").addEventListener("click", ({ target }) => {
  if (target.dataset.method) fill(target.dataset.method, target.dataset.path, target.dataset.body);
});
$("method").addEventListener("change", () => { $("payload").disabled = $("method").value === "GET"; });
$("console").addEventListener("submit", (event) => { event.preventDefault(); submit(); });
// ---------- ส่ง Flag (เซิร์ฟเวอร์เป็นคนตรวจ) ----------
async function sendFlag(flag) {
  $("flag").value = flag;
  $("flag-error").hidden = true;
  let message;
  try {
    const { ok, data } = await api("/api/flag", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ flag }),
    });
    if (ok) {
      $("flag-form").hidden = true;
      $("win").hidden = false;
      $("win").focus({ preventScroll: true });
      $("win").scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
      return;
    }
    message = data.error;
  } catch {
    message = "ติดต่อเซิร์ฟเวอร์ไม่ได้ ลองใหม่อีกครั้ง";
  }
  $("flag-error").textContent = `❌ ${message}`;
  $("flag-error").hidden = false;
}
$("flag-form").addEventListener("submit", (event) => { event.preventDefault(); sendFlag($("flag").value); });

const watcher = new ResizeObserver(place);
watcher.observe($("mansion"));
watcher.observe($("me"));

window.game = { openFile, sendFlag, send: (method, path, body) => { fill(method, path, body); return submit(); } };
refresh();
