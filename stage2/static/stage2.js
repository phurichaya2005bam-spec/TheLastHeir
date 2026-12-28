// ใช้ textContent เท่านั้น (กัน XSS)
const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const show = (el) => el.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
const door = $("door");
const clockGap = Number(door.dataset.now) * 1000 - Date.now();  // ให้นาฬิกาบนหน้าตรงกับเซิร์ฟเวอร์
let step = Number(door.dataset.step);
let unlockAt = Date.now() + Number(door.dataset.wait) * 1000;
let lockShown = false;

function render() {
  document.querySelectorAll(".step").forEach((el) => { el.hidden = Number(el.dataset.step) !== step; });
  document.querySelectorAll(".padlocks li").forEach((li, i) => {
    li.className = i < step ? "done" : i === step ? "now" : "";
    li.querySelector(".icon").textContent = i < step ? "🔓" : "🔒";
    li.querySelector(".state").textContent = i < step ? "ผ่านแล้ว" : i === step ? "กำลังปลด" : "";
  });
  door.classList.toggle("open", step === 3);
}

function say(text) {
  $("message").textContent = text;
  $("message").hidden = !text;
}

async function send(kind, body) {
  let res, data;
  try {
    res = await fetch(`/stage2/api/${kind}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    data = await res.json();
  } catch {
    say("❌ ติดต่อเซิร์ฟเวอร์ไม่ได้ ลองใหม่อีกครั้ง");
    return false;
  }
  if (res.status === 401) {
    location.href = "/stage1/";
    return false;
  }
  if (res.status === 409) {
    location.reload();
    return false;
  }
  if (!res.ok) {
    if (data.wait) unlockAt = Date.now() + data.wait * 1000;
    say(`❌ ${data.error}`);
    tick();
    show($("message"));
    return false;
  }
  say("");
  step = data.step;
  if (data.flag) $("flag").textContent = data.flag;
  render();
  if (step === 3) {
    $("win").focus({ preventScroll: true });
    show(door);
  } else {
    const form = document.querySelector(`.step[data-step="${step}"]`);
    form.querySelector("input").focus({ preventScroll: true });
    show(form);
  }
  return true;
}

function tick() {
  const wait = Math.ceil((unlockAt - Date.now()) / 1000);
  document.querySelectorAll("form.step button").forEach((b) => { b.disabled = wait > 0; });
  if (wait > 0) {
    lockShown = true;
    say(`⛔ ผิดครบ 5 ครั้ง ประตูล็อกชั่วคราว ลองใหม่ได้ในอีก ${wait} วินาที`);
  } else if (lockShown) {
    lockShown = false;
    say("");
  }
  const now = Date.now() + clockGap;
  const left = 30 - Math.floor(now / 1000) % 30;
  $("left").textContent = left;
  $("bar").style.width = `${left / 30 * 100}%`;
  $("clock").textContent = new Date(now).toLocaleTimeString("th-TH");
}

const actions = {
  password: () => send("password", { username: $("username").value, password: $("password").value }),
  pin: () => send("pin", { pin: [...document.querySelectorAll(".pin")].map((i) => i.value).join("") }),
  otp: () => send("otp", { code: $("code").value }),
};
for (const kind of Object.keys(actions)) {
  $(`form-${kind}`).addEventListener("submit", (event) => { event.preventDefault(); actions[kind](); });
}
render();
tick();
setInterval(tick, 500);
window.stage2 = { ...actions, show, getStep: () => step };
