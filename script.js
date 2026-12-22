const API = "http://127.0.0.1:5000";

const badge = document.getElementById("badge");
const earEl = document.getElementById("ear");
const closedEl = document.getElementById("closed");
const alertsEl = document.getElementById("alerts");
const logList = document.getElementById("logList");

async function updateStatus() {
  try {
    const res = await fetch(`${API}/status`);
    const d = await res.json();

    badge.className = "badge " + d.status;
    badge.textContent = d.whatsapp_sent
      ? "WHATSAPP ALERT SENT"
      : d.status.replace("_", " ");

    earEl.textContent = d.ear.toFixed(2);
    closedEl.textContent = d.closed_time.toFixed(1) + "s";
    alertsEl.textContent = d.alerts;

    if (d.logs.length > 0) {
      logList.classList.remove("muted");
      logList.innerHTML = d.logs
        .slice(0, 6)
        .map((l) => `<div class="log-item">${l}</div>`)
        .join("");
    }
  } catch {
    badge.className = "status " + d.status;
    badge.textContent = "PYTHON OFFLINE";
  }
}

setInterval(updateStatus, 250);