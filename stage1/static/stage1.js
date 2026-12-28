// ใช้ textContent เท่านั้น (กัน XSS)
const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const show = (el) => el.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });

async function post(url, body) {
  try {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return { ok: res.ok, data: await res.json() };
  } catch {
    return { ok: false, data: { error: "ติดต่อเซิร์ฟเวอร์ไม่ได้ ลองใหม่อีกครั้ง" } };
  }
}

async function unlock() {
  $("open").disabled = true;
  const { ok, data } = await post("/stage1/api/decrypt", { secret: $("secret").value, words: $("words").value });
  $("open").disabled = false;
  $("letter").className = ok ? "paper" : "paper denied";
  $("letter-title").textContent = ok ? "🔓 ไขข้อความสำเร็จ" : "⛔ ไขไม่ออก";
  $("letter-text").textContent = ok ? data.text : data.error;
  $("half1").classList.toggle("done", ok);
  $("half2").classList.toggle("done", ok);
  show($("letter"));
  return ok;
}

async function sendFlag(flag) {
  $("flag").value = flag;
  const { ok, data } = await post("/stage1/api/flag", { flag });
  $("flag-error").hidden = ok;
  if (!ok) {
    $("flag-error").textContent = `❌ ${data.error}`;
    return;
  }
  $("flag-form").hidden = true;
  $("win").hidden = false;
  $("win").focus({ preventScroll: true });
  show($("win"));
}

$("unlock").addEventListener("submit", (event) => { event.preventDefault(); unlock(); });
$("flag-form").addEventListener("submit", (event) => { event.preventDefault(); sendFlag($("flag").value); });
window.stage1 = { unlock, sendFlag, show };
