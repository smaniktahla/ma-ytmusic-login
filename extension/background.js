// Reads the YouTube cookies of the signed-in Chrome profile and posts them to the helper app,
// which only listens on 127.0.0.1. Nothing is sent anywhere else.
const RECEIVER = "http://127.0.0.1:47890/cookies";
const WATCHED = new Set(["__Secure-3PAPISID", "__Secure-1PAPISID", "SAPISID", "SID", "__Secure-3PSID", "LOGIN_INFO"]);
let timer = null;

async function sendCookies(reason) {
  const cookies = await chrome.cookies.getAll({ domain: "youtube.com" });
  const slim = cookies.map(c => ({ name: c.name, value: c.value, domain: c.domain }));
  try {
    const res = await fetch(RECEIVER, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason, cookies: slim }),
    });
    return res.ok ? "sent" : `helper said ${res.status}`;
  } catch (err) {
    return "helper app is not running";
  }
}

function sendSoon(reason) {           // cookie changes come in bursts; send once
  clearTimeout(timer);
  timer = setTimeout(() => sendCookies(reason), 5000);
}

chrome.runtime.onInstalled.addListener(() => { sendCookies("installed"); chrome.alarms.create("heartbeat", { periodInMinutes: 10 }); });
chrome.runtime.onStartup.addListener(() => { sendCookies("startup"); chrome.alarms.create("heartbeat", { periodInMinutes: 10 }); });
chrome.alarms.onAlarm.addListener(a => { if (a.name === "heartbeat") sendCookies("heartbeat"); });
chrome.cookies.onChanged.addListener(({ cookie }) => {
  if (cookie.domain.endsWith("youtube.com") && WATCHED.has(cookie.name)) sendSoon("cookie-changed");
});
chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg === "send-now") sendCookies("manual").then(reply);
  return true;
});
