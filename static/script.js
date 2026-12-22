"use strict";

/* ============================================================
   NEO DRIVE MONITOR - COMPLETE FRONTEND CONTROLLER
   Dashboard + GPS + Telegram + Emergency History + CSV Export
============================================================ */

const $ = (id) => document.getElementById(id);
const reduceMotion = window.matchMedia(
  "(prefers-reduced-motion: reduce)"
).matches;


/* ============================================================
   API HELPER
============================================================ */

async function api(url, options = {}) {
  const response = await fetch(url, {
    credentials: "same-origin",
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {})
    }
  });

  let data = {};

  try {
    data = await response.json();
  } catch (_) {
    // Some responses may not contain JSON.
  }

  if (!response.ok) {
    if (response.status === 401) {
      window.location.href = "/login";
      throw new Error("Session expired. Please sign in again.");
    }

    throw new Error(
      data.error ||
      data.message ||
      `Request failed (${response.status})`
    );
  }

  return data;
}


/* ============================================================
   SAFE TEXT HELPERS
============================================================ */

function createElement(tag, className, text) {
  const element = document.createElement(tag);

  if (className) element.className = className;
  if (text !== undefined && text !== null) {
    element.textContent = String(text);
  }

  return element;
}

function formatDate(value) {
  if (!value) return "Not available";

  const date = new Date(value.replace(" ", "T"));

  if (Number.isNaN(date.getTime())) return value;

  return date.toLocaleString();
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) {
    return "In progress";
  }

  const total = Math.max(0, Number(seconds) || 0);

  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const remainingSeconds = total % 60;

  if (hours > 0) {
    return `${hours}h ${minutes}m ${remainingSeconds}s`;
  }

  if (minutes > 0) {
    return `${minutes}m ${remainingSeconds}s`;
  }

  return `${remainingSeconds}s`;
}

function showMessage(element, message, isError = false) {
  if (!element) return;

  element.textContent = message;
  element.classList.toggle("error", isError);
}


/* ============================================================
   LOADER
============================================================ */

window.addEventListener("load", () => {
  const loader = $("loader");

  if (!loader) return;

  loader.style.opacity = "0";

  setTimeout(() => loader.remove(), 350);
});


/* ============================================================
   PARTICLE BACKGROUND
============================================================ */

(() => {
  const canvas = $("bgCanvas");

  if (!canvas) return;

  const ctx = canvas.getContext("2d");

  if (!ctx) return;

  let particles = [];
  let width = 0;
  let height = 0;
  let animationFrame = null;

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    width = window.innerWidth;
    height = window.innerHeight;

    canvas.width = width * dpr;
    canvas.height = height * dpr;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    particles = Array.from(
      { length: Math.min(65, Math.floor(width / 18)) },
      () => ({
        x: Math.random() * width,
        y: Math.random() * height,
        r: Math.random() * 1.5 + 0.3,
        dx: (Math.random() - 0.5) * 0.35,
        dy: (Math.random() - 0.5) * 0.35
      })
    );
  }

  function animate() {
    ctx.clearRect(0, 0, width, height);

    particles.forEach((particle) => {
      particle.x += particle.dx;
      particle.y += particle.dy;

      if (particle.x < 0 || particle.x > width) {
        particle.dx *= -1;
      }

      if (particle.y < 0 || particle.y > height) {
        particle.dy *= -1;
      }

      ctx.beginPath();
      ctx.arc(
        particle.x,
        particle.y,
        particle.r,
        0,
        Math.PI * 2
      );

      ctx.fillStyle = "rgba(39,217,242,.65)";
      ctx.fill();
    });

    if (!reduceMotion) {
      animationFrame = requestAnimationFrame(animate);
    }
  }

  resize();
  animate();

  window.addEventListener("resize", resize);

  window.addEventListener("beforeunload", () => {
    if (animationFrame) cancelAnimationFrame(animationFrame);
  });
})();


/* ============================================================
   DASHBOARD STATISTICS
============================================================ */

let statsTimer = null;

async function updateStats() {
  try {
    const data = await api("/stats");

    if ($("blinks")) {
      $("blinks").textContent = data.blinks ?? 0;
    }

    if ($("yawns")) {
      $("yawns").textContent = data.yawns ?? 0;
    }

    const status = $("status");
    const ring = $("safetyRing") || document.querySelector(".ring");
    const description = $("statusDescription");

    const drowsy = data.status === "DROWSY";

    if (status) {
      status.textContent = data.status || "UNKNOWN";
      status.style.color = drowsy
        ? "var(--red)"
        : "var(--green)";
    }

    if (ring) {
      ring.style.background = drowsy
        ? "conic-gradient(var(--red), #7c233d, var(--red))"
        : "conic-gradient(var(--green), rgba(39,217,242,.12), var(--green))";

      ring.style.boxShadow = drowsy
        ? "0 0 40px rgba(255,85,118,.28)"
        : "0 0 38px rgba(66,230,164,.16)";
    }

    if (description) {
      description.textContent = drowsy
        ? "Drowsiness detected. Please stop driving safely and take a rest."
        : "Driver attention is being monitored continuously.";

      description.style.color = drowsy
        ? "var(--red)"
        : "var(--muted)";
    }

  } catch (error) {
    console.error("Statistics update:", error.message);
  }
}

if ($("status")) {
  updateStats();
  statsTimer = setInterval(updateStats, 1500);
}


/* ============================================================
   SOUND TOGGLE
============================================================ */

const soundBtn = $("soundBtn");

if (soundBtn) {
  soundBtn.addEventListener("click", async () => {
    soundBtn.disabled = true;

    try {
      const data = await api("/toggle_sound", {
        method: "POST"
      });

      soundBtn.classList.toggle(
        "active",
        Boolean(data.sound)
      );

      soundBtn.innerHTML = data.sound
        ? '<i class="fa-solid fa-volume-high"></i><span>Sound ON</span>'
        : '<i class="fa-solid fa-volume-xmark"></i><span>Sound OFF</span>';

    } catch (error) {
      alert(error.message);

    } finally {
      soundBtn.disabled = false;
    }
  });
}


/* ============================================================
   EAR ANALYTICS GRAPH
============================================================ */

let chartInstance = null;
let graphTimer = null;

const graphPopup = $("graphPopup");
const graphBtn = $("graphBtn");

async function loadGraph() {
  const canvas = $("chart");

  if (!canvas || typeof Chart === "undefined") return;

  try {
    const data = await api("/graph_data");

    if (chartInstance) {
      chartInstance.destroy();
    }

    const styles = getComputedStyle(document.documentElement);

    const cyan =
      styles.getPropertyValue("--cyan").trim() || "#27d9f2";

    const red =
      styles.getPropertyValue("--red").trim() || "#ff5576";

    chartInstance = new Chart(canvas.getContext("2d"), {
      type: "line",

      data: {
        labels: data.time || [],

        datasets: [{
          label: "Eye Aspect Ratio",
          data: data.ear || [],
          borderColor: cyan,
          backgroundColor: "rgba(39,217,242,.10)",
          fill: true,
          tension: 0.35,
          borderWidth: 2,
          pointRadius: 2,
          pointHoverRadius: 5,

          pointBackgroundColor: (data.ear || []).map(
            value => value < 0.18 ? red : cyan
          )
        }]
      },

      options: {
        responsive: true,
        maintainAspectRatio: false,

        interaction: {
          intersect: false,
          mode: "index"
        },

        plugins: {
          legend: {
            labels: {
              color: "#b8c8dc"
            }
          },

          annotation: {
            annotations: {
              threshold: {
                type: "line",
                yMin: 0.18,
                yMax: 0.18,
                borderColor: red,
                borderDash: [6, 5],
                borderWidth: 2,

                label: {
                  display: true,
                  content: "Drowsiness threshold",
                  color: "#fff",
                  backgroundColor: "#a92e4b"
                }
              }
            }
          }
        },

        scales: {
          x: {
            ticks: {
              color: "#8193aa",
              maxTicksLimit: 8
            },

            grid: {
              color: "rgba(140,160,185,.08)"
            }
          },

          y: {
            title: {
              display: true,
              text: "EAR",
              color: "#b8c8dc"
            },

            ticks: {
              color: "#8193aa"
            },

            grid: {
              color: "rgba(140,160,185,.08)"
            }
          }
        }
      }
    });

  } catch (error) {
    console.error("Graph loading:", error.message);
  }
}

function openGraph() {
  if (!graphPopup) return;

  graphPopup.classList.add("show");
  graphPopup.setAttribute("aria-hidden", "false");

  loadGraph();

  clearInterval(graphTimer);
  graphTimer = setInterval(loadGraph, 4000);
}

function closeGraph() {
  if (!graphPopup) return;

  graphPopup.classList.remove("show");
  graphPopup.setAttribute("aria-hidden", "true");

  clearInterval(graphTimer);
}

if (graphBtn) {
  graphBtn.addEventListener("click", openGraph);
}

if ($("closeGraphBtn")) {
  $("closeGraphBtn").addEventListener("click", closeGraph);
}

if (graphPopup) {
  graphPopup.addEventListener("click", event => {
    if (event.target === graphPopup) {
      closeGraph();
    }
  });
}

document.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    closeGraph();
  }
});


/* ============================================================
   FULLSCREEN
============================================================ */

const fullBtn = $("fullBtn");

if (fullBtn) {
  function updateFullscreenButton() {
    fullBtn.innerHTML = document.fullscreenElement
      ? '<i class="fa-solid fa-compress"></i>'
      : '<i class="fa-solid fa-expand"></i>';
  }

  fullBtn.addEventListener("click", async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }

    } catch (error) {
      console.error("Fullscreen:", error);
    }
  });

  document.addEventListener(
    "fullscreenchange",
    updateFullscreenButton
  );
}


/* ============================================================
   CONTACT FEEDBACK
============================================================ */

function showContactMessage(message, isError = false) {
  const element = $("contactMessage");

  if (!element) return;

  element.textContent = message;

  element.style.color = isError
    ? "var(--red)"
    : "var(--cyan)";
}


/* ============================================================
   LOAD EMERGENCY CONTACTS
============================================================ */

async function loadEmergencyContacts() {
  const list = $("contactsList");

  if (!list) return;

  try {
    const contacts = await api("/api/emergency-contacts");

    list.replaceChildren();

    if ($("contactCount")) {
      $("contactCount").textContent =
        `${contacts.length} Contact${contacts.length === 1 ? "" : "s"}`;
    }

    if (!contacts.length) {
      list.textContent = "No emergency contacts added yet.";
      return;
    }

    contacts.forEach(contact => {
      const card = createElement("article", "contact-card");

      const details = createElement("div", "contact-details");

      const name = createElement(
        "h3",
        "",
        contact.name || "Unnamed contact"
      );

      const mobile = createElement(
        "p",
        "",
        contact.mobile || ""
      );

      const relation = createElement(
        "small",
        "",
        contact.relationship || "Contact"
      );

      const telegram = createElement("p", "telegram-status");

      telegram.textContent = contact.telegram_linked
        ? `● Telegram connected${contact.telegram_username ? " · @" + contact.telegram_username : ""}`
        : "○ Telegram not connected";

      details.append(name, mobile, relation, telegram);

      const actions = createElement("div", "contact-actions");

      const linkBtn = createElement(
        "button",
        "",
        contact.telegram_linked ? "Reconnect" : "Connect Telegram"
      );

      linkBtn.type = "button";
      linkBtn.addEventListener(
        "click",
        () => connectTelegram(contact.id)
      );

      const deleteBtn = createElement(
        "button",
        "delete-contact-btn",
        "Delete"
      );

      deleteBtn.type = "button";

      deleteBtn.addEventListener(
        "click",
        () => deleteEmergencyContact(contact.id)
      );

      actions.append(linkBtn, deleteBtn);

      card.append(details, actions);

      list.appendChild(card);
    });

  } catch (error) {
    list.textContent = error.message;
    console.error("Contact loading:", error);
  }
}


/* ============================================================
   ADD EMERGENCY CONTACT
============================================================ */

const addContactBtn = $("addContactBtn");

if (addContactBtn) {
  addContactBtn.addEventListener("click", async () => {
    const name = $("contactName")?.value.trim() || "";
    const mobile = $("contactMobile")?.value.trim() || "";
    const relationship =
      $("contactRelationship")?.value.trim() || "";

    if (!name || !mobile) {
      showContactMessage(
        "Please enter contact name and mobile number.",
        true
      );
      return;
    }

    addContactBtn.disabled = true;
    addContactBtn.textContent = "Adding...";

    try {
      const data = await api("/api/emergency-contacts", {
        method: "POST",
        body: JSON.stringify({
          name,
          mobile,
          relationship
        })
      });

      $("contactName").value = "";
      $("contactMobile").value = "";
      $("contactRelationship").value = "";

      showContactMessage(
        data.message || "Contact added successfully."
      );

      await loadEmergencyContacts();

    } catch (error) {
      showContactMessage(error.message, true);

    } finally {
      addContactBtn.disabled = false;

      addContactBtn.innerHTML =
        '<i class="fa-solid fa-plus"></i> Add Contact';
    }
  });
}


/* ============================================================
   TELEGRAM INVITATION
============================================================ */

async function connectTelegram(contactId) {
  showContactMessage(
    "Generating secure Telegram invitation..."
  );

  try {
    const data = await api(
      `/api/emergency-contacts/${encodeURIComponent(contactId)}/telegram-link`,
      { method: "POST" }
    );

    if (!data.link) {
      throw new Error("Invitation link was not returned.");
    }

    let box = $("telegramInviteBox");

    if (!box) {
      box = createElement("div", "telegram-invite-box");
      box.id = "telegramInviteBox";

      $("contactsList").after(box);
    }

    box.replaceChildren();

    const title = createElement(
      "h3",
      "",
      "Telegram invitation"
    );

    const message = createElement(
      "p",
      "",
      "Share this link with your emergency contact. They must open it and press Start in Telegram."
    );

    const input = document.createElement("input");

    input.readOnly = true;
    input.value = data.link;
    input.setAttribute(
      "aria-label",
      "Telegram invitation link"
    );

    const copy = createElement(
      "button",
      "",
      "Copy invitation link"
    );

    copy.type = "button";

    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(data.link);
        copy.textContent = "Copied!";

      } catch (_) {
        input.focus();
        input.select();

        const success = document.execCommand("copy");

        copy.textContent = success
          ? "Copied!"
          : "Please copy manually";
      }
    });

    const open = createElement(
      "button",
      "",
      "Open Telegram"
    );

    open.type = "button";

    open.addEventListener("click", () => {
      window.open(
        data.link,
        "_blank",
        "noopener,noreferrer"
      );
    });

    const expiry = createElement(
      "small",
      "",
      `Invitation expires in ${data.expires_in_minutes || 15} minutes and can be used once.`
    );

    box.append(
      title,
      message,
      input,
      copy,
      open,
      expiry
    );

    showContactMessage(
      "Invitation created. Share it with your contact."
    );

  } catch (error) {
    showContactMessage(error.message, true);
  }
}


/* ============================================================
   DELETE EMERGENCY CONTACT
============================================================ */

async function deleteEmergencyContact(contactId) {
  if (!confirm("Are you sure you want to delete this emergency contact?")) {
    return;
  }

  try {
    const data = await api(
      `/api/emergency-contacts/${encodeURIComponent(contactId)}`,
      { method: "DELETE" }
    );

    $("telegramInviteBox")?.remove();

    showContactMessage(
      data.message || "Contact deleted."
    );

    await loadEmergencyContacts();

  } catch (error) {
    showContactMessage(error.message, true);
  }
}


/* ============================================================
   GPS LOCATION
============================================================ */

const getLocationBtn = $("getLocationBtn");

if (getLocationBtn) {
  getLocationBtn.addEventListener("click", () => {
    if (!navigator.geolocation) {
      if ($("gpsStatus")) {
        $("gpsStatus").textContent =
          "This browser does not support location services.";
      }

      return;
    }

    getLocationBtn.disabled = true;

    getLocationBtn.innerHTML =
      '<i class="fa-solid fa-spinner fa-spin"></i> Locating...';

    if ($("gpsStatus")) {
      $("gpsStatus").textContent =
        "Requesting location permission...";
    }

    navigator.geolocation.getCurrentPosition(
      async position => {
        const latitude = position.coords.latitude;
        const longitude = position.coords.longitude;
        const accuracy = position.coords.accuracy;

        try {
          const data = await api("/api/location", {
            method: "POST",
            body: JSON.stringify({
              latitude,
              longitude,
              accuracy
            })
          });

          if ($("latitude")) {
            $("latitude").textContent = latitude.toFixed(6);
          }

          if ($("longitude")) {
            $("longitude").textContent = longitude.toFixed(6);
          }

          if ($("accuracy")) {
            $("accuracy").textContent =
              `${Math.round(accuracy)} metres`;
          }

          const mapLink = $("googleMapsLink");

          if (mapLink) {
            mapLink.href =
              `https://www.google.com/maps?q=${latitude},${longitude}`;

            mapLink.style.display = "inline-flex";
          }

          if ($("locationDetails")) {
            $("locationDetails").style.display = "grid";
          }

          if ($("gpsStatus")) {
            $("gpsStatus").textContent =
              data.message || "Location saved successfully.";
          }

        } catch (error) {
          if ($("gpsStatus")) {
            $("gpsStatus").textContent =
              `Location captured but could not be saved: ${error.message}`;
          }

        } finally {
          getLocationBtn.disabled = false;

          getLocationBtn.innerHTML =
            '<i class="fa-solid fa-satellite-dish"></i> Get Location';
        }
      },

      error => {
        const messages = {
          1: "Location permission denied. Allow location access in your browser.",
          2: "Location information is unavailable. Try again outdoors.",
          3: "Location request timed out. Please try again."
        };

        if ($("gpsStatus")) {
          $("gpsStatus").textContent =
            messages[error.code] || "Unable to retrieve location.";
        }

        getLocationBtn.disabled = false;

        getLocationBtn.innerHTML =
          '<i class="fa-solid fa-satellite-dish"></i> Get Location';
      },

      {
        enableHighAccuracy: true,
        timeout: 15000,
        maximumAge: 0
      }
    );
  });
}


/* ============================================================
   NEO SAFETY INTELLIGENCE - HISTORY UI
============================================================ */

let historyRefreshTimer = null;

function createHistorySection() {
  if ($("safetyHistory")) return $("safetyHistory");

  const contactsList = $("contactsList");

  if (!contactsList) return null;

  const anchor =
    contactsList.closest(".content-panel") ||
    contactsList.parentElement;

  if (!anchor) return null;

  const section = createElement("section", "history-section");
  section.id = "safetyHistory";

  const heading = createElement("div", "section-heading");

  const headingContent = document.createElement("div");

  const eyebrow = createElement(
    "p",
    "eyebrow",
    "NEO SAFETY INTELLIGENCE"
  );

  const title = createElement(
    "h2",
    "",
    "Safety History & Reports"
  );

  const subtitle = createElement(
    "p",
    "muted",
    "Review emergency alerts, delivery results and monitoring sessions."
  );

  headingContent.append(eyebrow, title, subtitle);

  const refreshButton = createElement(
    "button",
    "history-action-btn",
    "Refresh History"
  );

  refreshButton.type = "button";
  refreshButton.addEventListener("click", refreshHistory);

  heading.append(headingContent, refreshButton);

  const exportBar = createElement("div", "history-export-bar");

  const alertsExport = createElement(
    "a",
    "history-export-btn",
    "↓ Export Alert CSV"
  );

  alertsExport.href = "/api/export/alerts.csv";

  const sessionsExport = createElement(
    "a",
    "history-export-btn",
    "↓ Export Session CSV"
  );

  sessionsExport.href = "/api/export/sessions.csv";

  exportBar.append(alertsExport, sessionsExport);

  const alertPanel = createElement("div", "history-panel");

  const alertHeading = createElement(
    "div",
    "history-panel-heading"
  );

  alertHeading.append(
    createElement("h3", "", "Emergency Alert History"),
    createElement("span", "history-count", "Recent events")
  );

  const alertList = createElement("div", "history-list");
  alertList.id = "alertHistoryList";

  const sessionPanel = createElement("div", "history-panel");

  const sessionHeading = createElement(
    "div",
    "history-panel-heading"
  );

  sessionHeading.append(
    createElement("h3", "", "Monitoring Session Reports"),
    createElement("span", "history-count", "Session analytics")
  );

  const sessionList = createElement("div", "history-list");
  sessionList.id = "sessionHistoryList";

  alertPanel.append(alertHeading, alertList);
  sessionPanel.append(sessionHeading, sessionList);

  const feedback = createElement(
    "p",
    "history-feedback",
    ""
  );

  feedback.id = "historyFeedback";

  section.append(
    heading,
    exportBar,
    alertPanel,
    sessionPanel,
    feedback
  );

  anchor.insertAdjacentElement("afterend", section);

  return section;
}


/* ============================================================
   DELIVERY STATUS BADGE
============================================================ */

function createDeliveryBadge(label, success) {
  const badge = createElement(
    "span",
    success
      ? "delivery-badge delivery-success"
      : "delivery-badge delivery-failed",
    `${label}: ${success ? "Sent" : "Not sent"}`
  );

  return badge;
}


/* ============================================================
   LOAD EMERGENCY ALERT HISTORY
============================================================ */

async function loadAlertHistory() {
  const list = $("alertHistoryList");

  if (!list) return false;

  try {
    const alerts = await api("/api/history/alerts?limit=100");

    list.replaceChildren();

    if (!Array.isArray(alerts)) {
      throw new Error("Invalid alert history response.");
    }

    if (!alerts.length) {
      list.appendChild(
        createElement(
          "div",
          "history-empty",
          "No emergency alerts have been recorded yet."
        )
      );

      return true;
    }

    alerts.forEach(alert => {
      const card = createElement("article", "history-card");
      const top = createElement("div", "history-card-top");

      const title = createElement(
        "h4",
        "",
        alert.event_type || "Emergency event"
      );

      const date = createElement(
        "time",
        "history-date",
        formatDate(alert.created_at)
      );

      top.append(title, date);

      const driver = createElement(
        "p",
        "history-detail",
        `Driver: ${alert.driver_name || "Unknown"}`
      );

      const delivery = createElement("div", "delivery-row");

      delivery.append(
        createDeliveryBadge(
          "Telegram",
          Boolean(alert.telegram_success)
        ),
        createDeliveryBadge(
          "Gmail",
          Boolean(alert.gmail_success)
        )
      );

      const bottom = createElement(
        "div",
        "history-card-bottom"
      );

      const locationText = createElement(
        "span",
        "history-muted",
        alert.latitude !== null && alert.longitude !== null
          ? `GPS accuracy: ${alert.accuracy ?? "Unknown"} m`
          : "GPS location unavailable"
      );

      bottom.appendChild(locationText);

      if (alert.maps_url) {
        const mapLink = createElement(
          "a",
          "history-map-link",
          "View GPS location ↗"
        );

        mapLink.href = alert.maps_url;
        mapLink.target = "_blank";
        mapLink.rel = "noopener noreferrer";

        bottom.appendChild(mapLink);
      }

      card.append(top, driver, delivery, bottom);
      list.appendChild(card);
    });

    return true;

  } catch (error) {
    list.replaceChildren(
      createElement("div", "history-error", error.message)
    );

    console.error("Alert history loading:", error);
    return false;
  }
}

/* ============================================================
   LOAD MONITORING SESSION HISTORY
============================================================ */

async function loadSessionHistory() {
  const list = $("sessionHistoryList");

  if (!list) return false;

  try {
    const sessions = await api("/api/history/sessions?limit=100");

    list.replaceChildren();

    if (!Array.isArray(sessions)) {
      throw new Error("Invalid session history response.");
    }

    if (!sessions.length) {
      list.appendChild(
        createElement(
          "div",
          "history-empty",
          "No monitoring sessions have been recorded yet."
        )
      );

      return true;
    }

    sessions.forEach(item => {
      const card = createElement(
        "article",
        "history-card session-history-card"
      );

      const top = createElement("div", "history-card-top");

      const title = createElement(
        "h4",
        "",
        `Monitoring Session #${item.id}`
      );

      const status = createElement(
        "span",
        item.status === "ACTIVE"
          ? "session-status session-active"
          : "session-status session-completed",
        item.status || "UNKNOWN"
      );

      top.append(title, status);

      const driver = createElement(
        "p",
        "history-detail",
        `Driver: ${item.driver_name || "Unknown"}`
      );

      const dates = createElement("div", "session-dates");

      dates.append(
        createElement(
          "p",
          "",
          `Started: ${formatDate(item.started_at)}`
        ),
        createElement(
          "p",
          "",
          `Ended: ${formatDate(item.ended_at)}`
        )
      );

      const metrics = createElement(
        "div",
        "session-metrics"
      );

      const metricData = [
        ["Duration", formatDuration(item.duration_seconds)],
        ["Blinks", item.total_blinks ?? 0],
        ["Yawns", item.total_yawns ?? 0],
        ["Drowsiness alerts", item.total_alerts ?? 0]
      ];

      metricData.forEach(([label, value]) => {
        const metric = createElement("div", "session-metric");

        metric.append(
          createElement("small", "", label),
          createElement("strong", "", value)
        );

        metrics.appendChild(metric);
      });

      const detailsButton = createElement(
        "button",
        "history-action-btn session-details-btn",
        "View Session Details"
      );

      detailsButton.type = "button";

      const detailsBox = createElement(
        "div",
        "session-details-content"
      );

      detailsBox.hidden = true;

      detailsButton.addEventListener("click", async () => {
        if (!detailsBox.hidden) {
          detailsBox.hidden = true;
          detailsButton.textContent = "View Session Details";
          return;
        }

        detailsButton.disabled = true;
        detailsButton.textContent = "Loading...";

        try {
          const detail = await api(
            `/api/history/sessions/${encodeURIComponent(item.id)}`
          );

          detailsBox.replaceChildren();

          const alerts = Array.isArray(detail.alerts)
            ? detail.alerts
            : [];

          if (!alerts.length) {
            detailsBox.appendChild(
              createElement(
                "p",
                "history-muted",
                "No drowsiness alerts were recorded in this session."
              )
            );

          } else {
            alerts.forEach(alert => {
              const event = createElement(
                "div",
                "session-event"
              );

              event.append(
                createElement(
                  "strong",
                  "",
                  alert.event_type || "Drowsiness"
                ),
                createElement(
                  "small",
                  "",
                  formatDate(alert.created_at)
                )
              );

              if (
                alert.latitude !== null &&
                alert.longitude !== null
              ) {
                const map = createElement(
                  "a",
                  "history-map-link",
                  "View event location ↗"
                );

                map.href =
                  `https://www.google.com/maps?q=${alert.latitude},${alert.longitude}`;

                map.target = "_blank";
                map.rel = "noopener noreferrer";

                event.appendChild(map);
              }

              detailsBox.appendChild(event);
            });
          }

          detailsBox.hidden = false;
          detailsButton.textContent = "Hide Session Details";

        } catch (error) {
          detailsBox.replaceChildren(
            createElement("p", "history-error", error.message)
          );

          detailsBox.hidden = false;
          detailsButton.textContent = "Hide Session Details";

        } finally {
          detailsButton.disabled = false;
        }
      });

      card.append(
        top,
        driver,
        dates,
        metrics,
        detailsButton,
        detailsBox
      );

      list.appendChild(card);
    });

    return true;

  } catch (error) {
    list.replaceChildren(
      createElement("div", "history-error", error.message)
    );

    console.error("Session history loading:", error);
    return false;
  }
}

/* ============================================================
   REFRESH ALL HISTORY
============================================================ */

async function refreshHistory() {
  const feedback = $("historyFeedback");

  showMessage(feedback, "Refreshing safety history...");

  const results = await Promise.all([
    loadAlertHistory(),
    loadSessionHistory()
  ]);

  const alertsLoaded = results[0];
  const sessionsLoaded = results[1];

  if (alertsLoaded && sessionsLoaded) {
    showMessage(
      feedback,
      "Safety history updated successfully."
    );

  } else if (alertsLoaded || sessionsLoaded) {
    showMessage(
      feedback,
      "Partially updated. One history section could not be loaded.",
      true
    );

  } else {
    showMessage(
      feedback,
      "Unable to update safety history. Please check your connection and try again.",
      true
    );
  }
}

/* ============================================================
   INITIALIZE DASHBOARD
============================================================ */

if ($("contactsList")) {
  loadEmergencyContacts();

  const historySection = createHistorySection();

  if (historySection) {
    refreshHistory();

    historyRefreshTimer = setInterval(() => {
      loadAlertHistory();
      loadSessionHistory();
    }, 30000);
  }

  let contactsRefreshTimer = setInterval(
    loadEmergencyContacts,
    15000
  );

  window.addEventListener("beforeunload", () => {
    clearInterval(contactsRefreshTimer);
    clearInterval(statsTimer);
    clearInterval(graphTimer);
    clearInterval(historyRefreshTimer);
  });
}

/* ============================================================
   BROWSER WEBCAM + AI FRAME PROCESSING
============================================================ */

(() => {
  const video = document.getElementById("cameraVideo");
  const processedFrame = document.getElementById("processedFrame");

  const startBtn = document.getElementById("startMonitoringBtn");
  const stopBtn = document.getElementById("stopMonitoringBtn");
  const cameraStatus = document.getElementById("cameraStatus");

  if (!video || !startBtn || !stopBtn || !cameraStatus) {
    return;
  }

  let cameraStream = null;
  let monitoring = false;
  let processingLoop = false;
  let previousFrameURL = null;

  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d");

  canvas.width = 320;
  canvas.height = 240;

  function updateCameraStatus(message, type = "") {
    cameraStatus.textContent = message;
    cameraStatus.className = "camera-status " + type;
  }

  function releaseCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach(track => track.stop());
      cameraStream = null;
    }

    video.srcObject = null;

    if (previousFrameURL) {
      URL.revokeObjectURL(previousFrameURL);
      previousFrameURL = null;
    }

    processedFrame.removeAttribute("src");
    processedFrame.style.display = "none";
    video.style.display = "block";
  }

  // Start-to-start time between frames. The round trip is subtracted
  // from the wait, so a slow network no longer adds to the interval.
  const TARGET_PERIOD_MS = 200;

  async function sendCameraFrame() {
    if (!monitoring || !cameraStream) {
      processingLoop = false;
      return;
    }

    const startedAt = performance.now();

    try {
      if (video.readyState < 2) {
        setTimeout(sendCameraFrame, 500);
        return;
      }

      context.drawImage(
        video,
        0,
        0,
        canvas.width,
        canvas.height
      );

      const frameBlob = await new Promise(resolve => {
        canvas.toBlob(resolve, "image/jpeg", 0.80);
      });

      if (!frameBlob || !monitoring) {
        return;
      }

      const response = await fetch("/api/monitoring/frame", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "image/jpeg"
        },
        body: frameBlob
      });

      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || "Frame processing failed.");
      }

      const processedBlob = await response.blob();

      if (!monitoring) {
        return;
      }

      const newFrameURL = URL.createObjectURL(processedBlob);

      if (previousFrameURL) {
        URL.revokeObjectURL(previousFrameURL);
      }

      previousFrameURL = newFrameURL;
      processedFrame.src = newFrameURL;

      processedFrame.style.display = "block";
      video.style.display = "none";

    } catch (error) {
    console.error("Camera processing:", error);

    if (monitoring) {
        sendCameraFrame.retryCount = (sendCameraFrame.retryCount || 0) + 1;

        if (sendCameraFrame.retryCount <= 3) {
            updateCameraStatus("SERVER BUSY - RETRYING", "error");

            setTimeout(() => {
                if (monitoring) {
                    sendCameraFrame();
                }
            }, 2000);

            return;
        }

        updateCameraStatus("PROCESSING FAILED", "error");
        await stopMonitoring();
        sendCameraFrame.retryCount = 0;
        return;
    }
}

    if (monitoring) {
      const elapsed = performance.now() - startedAt;
      setTimeout(sendCameraFrame, Math.max(0, TARGET_PERIOD_MS - elapsed));
    } else {
      processingLoop = false;
    }
  }

  async function startMonitoring() {
    if (monitoring || startBtn.disabled) {
      return;
    }

    startBtn.disabled = true;
    updateCameraStatus("REQUESTING CAMERA...");

    try {
      // Access the user's browser webcam.
      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 640 },
          height: { ideal: 480 },
          facingMode: "user"
        },
        audio: false
      });

      video.srcObject = cameraStream;
      await video.play();

      updateCameraStatus("STARTING AI ENGINE...");

      // Create a monitoring session in Flask / Neon.
      const response = await fetch("/api/monitoring/start", {
        method: "POST",
        credentials: "same-origin"
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not start monitoring.");
      }

      monitoring = true;
      processingLoop = true;

      startBtn.disabled = true;
      stopBtn.disabled = false;

      updateCameraStatus("AI MONITORING ACTIVE", "active");

      sendCameraFrame();

    } catch (error) {
      console.error("Monitoring start:", error);

      monitoring = false;
      processingLoop = false;

      releaseCamera();

      startBtn.disabled = false;
      stopBtn.disabled = true;

      updateCameraStatus(error.message, "error");
      alert(error.message);
    }
  }

  async function stopMonitoring() {
    if (!monitoring && !cameraStream) {
      return;
    }

    monitoring = false;
    processingLoop = false;

    stopBtn.disabled = true;
    updateCameraStatus("STOPPING MONITORING...");

    releaseCamera();

    try {
      const response = await fetch("/api/monitoring/stop", {
        method: "POST",
        credentials: "same-origin"
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not stop monitoring.");
      }

      updateCameraStatus("CAMERA OFFLINE");

    } catch (error) {
      console.error("Monitoring stop:", error);
      updateCameraStatus("STOP ERROR", "error");
    }

    startBtn.disabled = false;
    stopBtn.disabled = true;
  }

  startBtn.addEventListener("click", startMonitoring);
  stopBtn.addEventListener("click", stopMonitoring);

  window.addEventListener("beforeunload", () => {
    monitoring = false;

    if (cameraStream) {
      cameraStream.getTracks().forEach(track => track.stop());
    }

    if (previousFrameURL) {
      URL.revokeObjectURL(previousFrameURL);
    }
  });

})();

/* ============================================================
   PERSONALIZED BROWSER VOICE ALERT
============================================================ */

(() => {
  const startBtn = document.getElementById("startMonitoringBtn");
  const stopBtn = document.getElementById("stopMonitoringBtn");

  if (!startBtn || !stopBtn) return;

  let lastRevision = -1;
  let voiceTimer = null;
  let speaking = false;

  function speakWarning(driverName) {
    if (!("speechSynthesis" in window)) {
      console.warn("Browser speech synthesis is unavailable.");
      return;
    }

    window.speechSynthesis.cancel();

    const message = new SpeechSynthesisUtterance(
      `Wake up ${driverName}. You are feeling drowsy. Please stay alert.`
    );

    message.lang = "en-US";
    message.rate = 0.95;
    message.pitch = 1.0;
    message.volume = 1.0;

    speaking = true;

    message.onend = () => {
      speaking = false;
    };

    message.onerror = () => {
      speaking = false;
    };

    window.speechSynthesis.speak(message);
  }

  function stopWarning() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }

    speaking = false;
  }

  async function checkVoiceAlert() {
    if (stopBtn.disabled) {
      if (speaking) stopWarning();
      return;
    }

    try {
      const response = await fetch(
        "/api/monitoring/voice-alert",
        { credentials: "same-origin" }
      );

      if (!response.ok) return;

      const data = await response.json();

      if (data.revision === lastRevision) return;

      lastRevision = data.revision;

      if (data.active) {
        speakWarning(data.driver_name || "Driver");
      } else {
        stopWarning();
      }

    } catch (error) {
      console.error("Voice alert polling:", error);
    }
  }

  function startVoicePolling() {
    if (voiceTimer) return;

    lastRevision = -1;
    checkVoiceAlert();

    voiceTimer = setInterval(checkVoiceAlert, 300);
  }

  function stopVoicePolling() {
    if (voiceTimer) {
      clearInterval(voiceTimer);
      voiceTimer = null;
    }

    stopWarning();
    lastRevision = -1;
  }

  startBtn.addEventListener("click", startVoicePolling);
  stopBtn.addEventListener("click", stopVoicePolling);

  window.addEventListener("beforeunload", stopVoicePolling);

})();


/* ============================================================
   FATIGUE INTELLIGENCE
============================================================ */

(() => {
  const startBtn = document.getElementById("startMonitoringBtn");
  const stopBtn = document.getElementById("stopMonitoringBtn");
  const levelPill = document.getElementById("fatigueLevel");

  if (!startBtn || !stopBtn || !levelPill) {
    return;
  }

  const $ = id => document.getElementById(id);

  let timer = null;
  let breakAnnounced = false;

  function formatClock(totalSeconds) {
    totalSeconds = Math.max(0, Math.round(totalSeconds));
    const h = Math.floor(totalSeconds / 3600);
    const m = Math.floor((totalSeconds % 3600) / 60);
    const s = totalSeconds % 60;
    const mm = String(m).padStart(2, "0");
    const ss = String(s).padStart(2, "0");
    return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
  }

  function resetLive() {
    levelPill.textContent = "NOT MONITORING";
    levelPill.className = "count-pill risk-idle";

    $("fatigueFill").style.width = "0%";
    $("fatigueFill").className = "fatigue-fill";

    $("fatigueScore").textContent = "--";
    $("perclosValue").textContent = "--";
    $("driveTime").textContent = "--";
    $("tripAlerts").textContent = "--";

    $("breakBanner").style.display = "none";
    breakAnnounced = false;

    document.dispatchEvent(new CustomEvent("neo:reset"));
  }

  function speak(text) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }

  function renderLive(data) {
    const risk = data.fatigue_level.toLowerCase();

    levelPill.textContent = data.fatigue_level + " RISK";
    levelPill.className = "count-pill risk-" + risk;

    $("fatigueFill").style.width = data.fatigue_score + "%";
    $("fatigueFill").className = "fatigue-fill risk-" + risk;

    $("fatigueScore").textContent = data.fatigue_score + " / 100";
    $("perclosValue").textContent = data.perclos + "%";
    $("driveTime").textContent = formatClock(data.drive_minutes * 60);
    $("tripAlerts").textContent = data.alerts;

    if (data.break_due) {
      const minutes = Math.round(data.drive_minutes);
      $("breakText").textContent =
        `You have been driving for ${minutes} minute${minutes === 1 ? "" : "s"}. Please take a break.`;
      $("breakBanner").style.display = "flex";

      if (!breakAnnounced) {
        breakAnnounced = true;
        speak("You have been driving for a long time. Please take a break.");
      }
    } else {
      $("breakBanner").style.display = "none";
    }
  }

  function renderSummary(summary) {
    $("sumScore").textContent = summary.safety_score;

    const rating = $("sumRating");
    rating.textContent = summary.rating;
    rating.className = "trip-rating rating-" + summary.rating.toLowerCase();

    $("sumDuration").textContent = formatClock(summary.duration_seconds);
    $("sumAlerts").textContent = summary.alerts;
    $("sumPeak").textContent = summary.peak_fatigue + " / 100";
    $("sumBlinksYawns").textContent = `${summary.blinks} / ${summary.yawns}`;

    $("tripSummary").style.display = "block";
  }

  async function poll() {
    try {
      const response = await fetch("/api/monitoring/insights", {
        credentials: "same-origin"
      });

      if (!response.ok) return;

      const data = await response.json();

      if (data.active) {
        renderLive(data);
        document.dispatchEvent(
          new CustomEvent("neo:insights", { detail: data })
        );
      }

    } catch (error) {
      console.error("Fatigue insights:", error);
    }
  }

  function startPolling() {
    if (timer) return;

    $("tripSummary").style.display = "none";
    breakAnnounced = false;

    poll();
    timer = setInterval(poll, 2000);
  }

  async function stopPolling() {
    if (timer) {
      clearInterval(timer);
      timer = null;
    }

    resetLive();

    // The server stores the finished trip summary; fetch it.
    for (let attempt = 0; attempt < 4; attempt++) {
      await new Promise(resolve => setTimeout(resolve, 900));

      try {
        const response = await fetch("/api/monitoring/insights", {
          credentials: "same-origin"
        });

        if (!response.ok) continue;

        const data = await response.json();

        if (!data.active && data.summary) {
          renderSummary(data.summary);
          document.dispatchEvent(
            new CustomEvent("neo:summary", { detail: data.summary })
          );
          return;
        }

      } catch (error) {
        console.error("Trip summary:", error);
      }
    }
  }

  $("breakAckBtn").addEventListener("click", async () => {
    try {
      await fetch("/api/monitoring/break-ack", {
        method: "POST",
        credentials: "same-origin"
      });
    } catch (error) {
      console.error("Break acknowledge:", error);
    }

    breakAnnounced = false;
    $("breakBanner").style.display = "none";
  });

  startBtn.addEventListener("click", startPolling);
  stopBtn.addEventListener("click", stopPolling);

  window.addEventListener("beforeunload", () => {
    if (timer) clearInterval(timer);
  });
})();


/* ============================================================
   DRIVER SAFETY TOOLKIT: ATTENTION MONITOR + SOS
============================================================ */

(() => {
  const attnCard = document.getElementById("attnCard");
  const sosBtn = document.getElementById("sosBtn");

  if (!attnCard || !sosBtn) {
    return;
  }

  const $ = id => document.getElementById(id);

  let lastDistractionCount = 0;

  function formatSeconds(totalSeconds) {
    totalSeconds = Math.max(0, Math.round(totalSeconds));
    const m = Math.floor(totalSeconds / 60);
    const s = totalSeconds % 60;
    return m > 0 ? `${m}m ${s}s` : `${s}s`;
  }

  function speak(text) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }

  /* ---------------- ATTENTION ---------------- */

  const HINTS = {
    CALIBRATING: "Look straight ahead. Learning your normal head position...",
    FOCUSED: "Eyes on the road. Attention is normal.",
    DISTRACTED: "You are looking away from the road. Please focus ahead."
  };

  document.addEventListener("neo:insights", event => {
    const data = event.detail;
    const status = data.attention || "CALIBRATING";

    const statusEl = $("attnStatus");
    statusEl.textContent = status;
    statusEl.className = "attn-status attn-" + status.toLowerCase();

    $("attnHint").textContent = HINTS[status] || "";
    $("attnEvents").textContent = data.distraction_events;
    $("attnTime").textContent = formatSeconds(data.distracted_seconds);

    attnCard.classList.toggle("is-distracted", status === "DISTRACTED");

    if (data.distraction_events > lastDistractionCount) {
      speak("Please keep your eyes on the road.");
    }

    lastDistractionCount = data.distraction_events;
  });

  document.addEventListener("neo:reset", () => {
    const statusEl = $("attnStatus");
    statusEl.textContent = "NOT MONITORING";
    statusEl.className = "attn-status";

    $("attnHint").textContent =
      "Start monitoring and look straight ahead for a few seconds so the system learns your normal position.";
    $("attnEvents").textContent = "--";
    $("attnTime").textContent = "--";

    attnCard.classList.remove("is-distracted");
    lastDistractionCount = 0;
  });

  document.addEventListener("neo:summary", event => {
    const summary = event.detail;

    $("sumDistractions").textContent = summary.distraction_events ?? 0;
    $("sumDistractedTime").textContent =
      formatSeconds(summary.distracted_seconds ?? 0);
  });

  /* ---------------- SOS (HOLD 2 SECONDS) ---------------- */

  const HOLD_MS = 2000;

  let holdTimer = null;
  let sending = false;

  function getPosition() {
    return new Promise(resolve => {
      if (!navigator.geolocation) {
        resolve(null);
        return;
      }

      navigator.geolocation.getCurrentPosition(
        position => resolve({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          accuracy: position.coords.accuracy
        }),
        () => resolve(null),
        { enableHighAccuracy: true, timeout: 4000, maximumAge: 10000 }
      );
    });
  }

  function setStatus(text, ok) {
    const el = $("sosStatus");
    el.textContent = text;
    el.style.color = ok === true ? "var(--green)"
      : ok === false ? "var(--red)" : "";
  }

  async function sendSOS() {
    if (sending) return;
    sending = true;
    sosBtn.disabled = true;

    setStatus("Getting your location and alerting your contacts...");

    try {
      const position = await getPosition();

      const response = await fetch("/api/sos", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(position || {})
      });

      const result = await response.json().catch(() => ({}));

      if (response.ok && result.success) {
        const where = result.location_shared
          ? "with your location"
          : "without GPS (location unavailable)";

        const how = result.telegram_sent > 0
          ? `${result.telegram_sent} contact(s) on Telegram`
          : "your emergency email";

        setStatus(`SOS sent to ${how}, ${where}.`, true);
        speak("S O S sent. Help is on the way.");

      } else if (response.status === 429) {
        setStatus(
          `SOS was already sent. You can send again in ${result.retry_after || 20} seconds.`,
          false
        );

      } else {
        setStatus(
          result.message || "SOS could not be sent. Call for help directly.",
          false
        );
      }

    } catch (error) {
      console.error("SOS error:", error);
      setStatus("Network error. Call for help directly.", false);

    } finally {
      sending = false;
      setTimeout(() => { sosBtn.disabled = false; }, 3000);
    }
  }

  function startHold(event) {
    if (sending || sosBtn.disabled) return;

    event.preventDefault();

    sosBtn.classList.add("holding");
    setStatus("Keep holding to send SOS...");

    holdTimer = setTimeout(() => {
      holdTimer = null;
      sosBtn.classList.remove("holding");
      sendSOS();
    }, HOLD_MS);
  }

  function cancelHold() {
    if (holdTimer) {
      clearTimeout(holdTimer);
      holdTimer = null;
      setStatus("SOS cancelled. Hold for the full 2 seconds to send.");
    }

    sosBtn.classList.remove("holding");
  }

  sosBtn.addEventListener("pointerdown", startHold);
  sosBtn.addEventListener("pointerup", cancelHold);
  sosBtn.addEventListener("pointerleave", cancelHold);
  sosBtn.addEventListener("pointercancel", cancelHold);
  sosBtn.addEventListener("contextmenu", event => event.preventDefault());
})();


/* ============================================================
   ESCALATING ALERT LADDER (CHIME, ALARM, INCIDENT PREVIEW)
============================================================ */

(() => {
  const panel = document.getElementById("tierPanel");
  const startBtn = document.getElementById("startMonitoringBtn");
  const stopBtn = document.getElementById("stopMonitoringBtn");

  if (!panel || !startBtn || !stopBtn) {
    return;
  }

  const $ = id => document.getElementById(id);

  const POLL_MS = 700;
  const CHIME_REPEAT_MS = 60000;

  let timer = null;
  let busy = false;
  let soundOn = true;
  let lastChime = 0;
  let previousTier = 0;
  let criticalSeen = false;

  /* ---------------- AUDIO (generated in the browser) ---------------- */

  let audioContext = null;
  let sirenTimer = null;

  function audio() {
    if (!audioContext) {
      const Context = window.AudioContext || window.webkitAudioContext;

      if (!Context) return null;

      audioContext = new Context();
    }

    if (audioContext.state === "suspended") {
      audioContext.resume();
    }

    return audioContext;
  }

  function chime() {
    const context = audio();

    if (!context || !soundOn) return;

    const start = context.currentTime;

    [660, 880].forEach((frequency, index) => {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      const at = start + index * 0.28;

      oscillator.type = "sine";
      oscillator.frequency.value = frequency;

      gain.gain.setValueAtTime(0.0001, at);
      gain.gain.exponentialRampToValueAtTime(0.12, at + 0.05);
      gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.9);

      oscillator.connect(gain);
      gain.connect(context.destination);

      oscillator.start(at);
      oscillator.stop(at + 1);
    });
  }

  function startSiren() {
    if (sirenTimer || !soundOn) return;

    let high = false;

    const beep = () => {
      const context = audio();

      if (!context) return;

      const oscillator = context.createOscillator();
      const gain = context.createGain();

      oscillator.type = "square";
      oscillator.frequency.value = high ? 960 : 720;
      high = !high;

      gain.gain.value = 0.25;

      oscillator.connect(gain);
      gain.connect(context.destination);

      oscillator.start();
      oscillator.stop(context.currentTime + 0.3);
    };

    beep();
    sirenTimer = setInterval(beep, 380);
  }

  function stopSiren() {
    if (sirenTimer) {
      clearInterval(sirenTimer);
      sirenTimer = null;
    }
  }

  /* ---------------- RENDERING ---------------- */

  const TIER_LABELS = ["NORMAL", "EARLY WARNING", "ALARM", "CRITICAL"];

  function renderIdle() {
    $("tierPill").textContent = "NOT MONITORING";
    $("tierBanner").style.display = "none";
    $("tierMeterFill").style.width = "0%";
    $("tierMeterText").textContent = "0.0 s";

    panel.querySelectorAll(".tier-step").forEach(step => {
      step.classList.remove("reached", "current");
    });

    previousTier = 0;
    criticalSeen = false;
  }

  function banner(data) {
    const tier = data.tier;

    if (tier === 0) return null;

    if (tier === 1) {
      return "Early warning: signs of fatigue detected. Consider taking a break.";
    }

    if (tier === 2) {
      return "ALARM: your eyes are closed. Wake up and look at the road!";
    }

    let text =
      `CRITICAL: eyes closed for ${data.eyes_closed_seconds} s. ` +
      "Emergency contacts are being notified and a snapshot is being saved.";

    if (data.last_incident_id) {
      text += ` Incident #${data.last_incident_id} logged.`;
    }

    return text;
  }

  function render(data) {
    const tier = data.tier;

    $("tierPill").textContent =
      tier === 0 ? "ALL CLEAR" : TIER_LABELS[tier];

    panel.querySelectorAll(".tier-step").forEach(step => {
      const stepTier = Number(step.dataset.tier);

      step.classList.toggle("reached", stepTier <= tier);
      step.classList.toggle("current", stepTier === tier);
    });

    const percent = Math.min(
      100,
      (data.eyes_closed_seconds / data.critical_seconds) * 100
    );

    $("tierMeterFill").style.width = percent + "%";
    $("tierMeterText").textContent =
      `${Number(data.eyes_closed_seconds).toFixed(1)} s`;

    const text = banner(data);
    const bannerEl = $("tierBanner");

    if (text) {
      bannerEl.textContent = text;
      bannerEl.className = "tier-banner tier-" + tier;
      bannerEl.style.display = "block";
    } else {
      bannerEl.style.display = "none";
    }

    // Sounds
    const now = Date.now();

    if (tier === 1 && now - lastChime > CHIME_REPEAT_MS) {
      lastChime = now;
      chime();
    }

    if (tier >= 2) {
      startSiren();
    } else {
      stopSiren();
    }

    // Show the saved snapshot shortly after a critical escalation.
    if (tier === 3 && !criticalSeen) {
      criticalSeen = true;
      setTimeout(loadLatestIncident, 4000);
      setTimeout(loadLatestIncident, 10000);
    }

    if (tier < 3) {
      criticalSeen = false;
    }

    previousTier = tier;
  }

  /* ---------------- POLLING ---------------- */

  async function poll() {
    if (busy) return;
    busy = true;

    try {
      const response = await fetch("/api/monitoring/tier", {
        credentials: "same-origin"
      });

      if (!response.ok) return;

      const data = await response.json();

      if (data.active) {
        render(data);
      } else {
        stopSiren();
        renderIdle();
      }

    } catch (error) {
      console.error("Tier polling:", error);

    } finally {
      busy = false;
    }
  }

  function startPolling() {
    audio();

    if (timer) return;

    poll();
    timer = setInterval(poll, POLL_MS);
  }

  function stopPolling() {
    if (timer) {
      clearInterval(timer);
      timer = null;
    }

    stopSiren();
    renderIdle();
  }

  /* ---------------- LATEST INCIDENT ---------------- */

  async function loadLatestIncident() {
    try {
      const response = await fetch("/api/incidents?limit=1", {
        credentials: "same-origin"
      });

      if (!response.ok) return;

      const incidents = await response.json();

      if (!incidents.length) return;

      const incident = incidents[0];
      const when = new Date(incident.created_at);

      $("latestIncidentTitle").textContent = "Incident #" + incident.id;

      $("latestIncidentMeta").textContent =
        (isNaN(when) ? incident.created_at : when.toLocaleString()) +
        ` | eyes closed ${incident.eyes_closed_seconds ?? "-"} s`;

      const image = $("latestIncidentImg");

      if (incident.snapshot_url) {
        image.src = incident.snapshot_url + "?t=" + Date.now();
        image.style.display = "block";
      } else {
        image.style.display = "none";
      }

      $("latestIncident").style.display = "flex";

    } catch (error) {
      console.error("Latest incident:", error);
    }
  }

  /* ---------------- CONTROLS ---------------- */

  $("tierSoundBtn").addEventListener("click", () => {
    soundOn = !soundOn;
    $("tierSoundBtn").textContent =
      "Browser sounds: " + (soundOn ? "ON" : "OFF");

    if (!soundOn) stopSiren();
  });

  $("testChimeBtn").addEventListener("click", () => {
    chime();
  });

  $("testAlarmBtn").addEventListener("click", () => {
    startSiren();
    setTimeout(() => {
      if (previousTier < 2) stopSiren();
    }, 2000);
  });

  startBtn.addEventListener("click", startPolling);
  stopBtn.addEventListener("click", stopPolling);

  window.addEventListener("beforeunload", () => {
    stopSiren();
    if (timer) clearInterval(timer);
  });

  loadLatestIncident();
})();