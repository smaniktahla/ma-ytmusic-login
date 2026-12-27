document.getElementById("b").onclick = async () => {
  const s = document.getElementById("s");
  s.textContent = "Sending...";
  s.textContent = await chrome.runtime.sendMessage("send-now");
};
