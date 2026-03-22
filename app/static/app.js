const state = {
  dashboard: null,
  selectedInsightId: null,
  busy: false,
};

function metricKind(metricKey) {
  return metricKey.includes("rate") ? "rate" : "number";
}

function formatMetric(metricKey, value) {
  if (value === null || value === undefined) return "—";
  if (metricKind(metricKey) === "rate") return `${(value * 100).toFixed(2)}%`;
  if (Math.abs(value) >= 1000) {
    return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
  }
  return value.toFixed(2);
}

function formatImpact(value, unit) {
  if (value === null || value === undefined) return "—";
  if (unit === "usd") {
    return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
  }
  if (unit === "rate") {
    return `${(value * 100).toFixed(2)} pp`;
  }
  return value.toFixed(2);
}

async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed: ${response.status}`);
  }
  return response.json();
}

async function loadDashboard(selectedInsightId = state.selectedInsightId) {
  const query = selectedInsightId ? `?selected_insight_id=${selectedInsightId}` : "";
  state.dashboard = await api(`/api/dashboard${query}`);
  state.selectedInsightId = state.dashboard.selected_insight?.id || null;
  render();
}

function setStatus(message, visible = true) {
  const banner = document.getElementById("status-banner");
  banner.hidden = !visible;
  banner.textContent = message;
}

function setBusy(isBusy, message = "") {
  state.busy = isBusy;
  document.getElementById("refresh-button").disabled = isBusy;
  document.getElementById("inject-button").disabled = isBusy;
  document.getElementById("reset-button").disabled = isBusy;
  if (isBusy) {
    setStatus(message, true);
  } else {
    setStatus("Ready.", false);
  }
}

function renderInsights() {
  const insightList = document.getElementById("insight-list");
  const count = document.getElementById("insight-count");
  const insights = state.dashboard?.insights || [];
  count.textContent = insights.length;
  if (!insights.length) {
    insightList.innerHTML = `<div class="empty-state">No insights yet. Run the monitor after seeding the demo.</div>`;
    return;
  }

  insightList.innerHTML = insights
    .map(
      (insight) => `
        <article class="insight-card ${insight.id === state.selectedInsightId ? "active" : ""}" data-insight-id="${insight.id}">
          <div class="insight-title">
            <span>${insight.metric_label}</span>
            <span class="severity-pill">S${Math.round(insight.severity)}</span>
          </div>
          <div class="insight-meta">${insight.grain_date}</div>
          <p>${insight.summary}</p>
        </article>
      `
    )
    .join("");

  insightList.querySelectorAll(".insight-card").forEach((card) => {
    card.addEventListener("click", async () => {
      state.selectedInsightId = Number(card.dataset.insightId);
      await loadDashboard(state.selectedInsightId);
    });
  });
}

function buildChart(chart, metricKey) {
  if (!chart || !chart.dates?.length) {
    return `<div class="empty-state">No chart data available.</div>`;
  }

  const actual = chart.actual;
  const expected = chart.expected.map((value) => (value === null ? actual[0] : value));
  const lower = chart.lower.map((value) => (value === null ? actual[0] : value));
  const upper = chart.upper.map((value) => (value === null ? actual[0] : value));
  const values = [...actual, ...expected, ...lower, ...upper].filter((value) => Number.isFinite(value));
  const min = Math.min(...values);
  const max = Math.max(...values);
  const x = (index) => 40 + (index * 720) / Math.max(actual.length - 1, 1);
  const y = (value) => 200 - ((value - min) / Math.max(max - min, 1e-6)) * 160;
  const path = (series) =>
    series
      .map((value, index) => `${index === 0 ? "M" : "L"} ${x(index).toFixed(2)} ${y(value).toFixed(2)}`)
      .join(" ");
  const bandTop = upper.map((value, index) => `${x(index).toFixed(2)},${y(value).toFixed(2)}`).join(" ");
  const bandBottom = lower
    .map((value, index) => `${x(actual.length - 1 - index).toFixed(2)},${y(lower[lower.length - 1 - index]).toFixed(2)}`)
    .join(" ");
  const focusIndex = actual.length - 1;
  const ticks = [0, Math.floor(actual.length / 2), actual.length - 1]
    .filter((value, index, items) => items.indexOf(value) === index)
    .map(
      (index) =>
        `<text x="${x(index)}" y="228" class="chart-label" text-anchor="middle">${chart.dates[index].slice(5)}</text>`
    )
    .join("");

  return `
    <svg viewBox="0 0 800 240" role="img" aria-label="${metricKey} anomaly chart">
      <rect x="0" y="0" width="800" height="240" rx="24" fill="rgba(255,255,255,0.28)"></rect>
      <line x1="40" y1="200" x2="760" y2="200" stroke="rgba(36,23,10,0.15)"></line>
      <polygon points="${bandTop} ${bandBottom}" class="chart-band"></polygon>
      <path d="${path(expected)}" class="chart-expected"></path>
      <path d="${path(actual)}" class="chart-actual"></path>
      <circle cx="${x(focusIndex)}" cy="${y(actual[focusIndex])}" r="5" class="chart-focus"></circle>
      ${ticks}
    </svg>
  `;
}

function renderSelectedInsight() {
  const selected = state.dashboard?.selected_insight;
  document.getElementById("metric-title").textContent = selected ? selected.metric_label : "No insight selected";
  document.getElementById("metric-subtitle").textContent = selected
    ? `${selected.grain_date} • ${selected.direction} • confidence ${Math.round(selected.confidence * 100)}%`
    : "Select an insight to inspect the baseline, drivers, and action loop.";
  document.getElementById("actual-value").textContent = selected ? formatMetric(selected.metric_key, selected.actual_value) : "—";
  document.getElementById("expected-value").textContent = selected ? formatMetric(selected.metric_key, selected.expected_value) : "—";
  document.getElementById("impact-value").textContent = selected ? formatImpact(selected.gross_impact, selected.impact_unit) : "—";
  document.getElementById("chart-container").innerHTML = selected ? buildChart(selected.chart, selected.metric_key) : `<div class="empty-state">No chart data.</div>`;

  const drivers = document.getElementById("drivers-list");
  drivers.innerHTML = selected?.drivers?.length
    ? selected.drivers
        .map(
          (driver) => `
            <div class="driver-card">
              <div>
                <strong>${driver.dimension_name} = ${driver.slice_value}</strong>
                <div class="driver-subtle">Actual ${driver.actual_value.toFixed(2)} vs expected ${driver.expected_value.toFixed(2)}</div>
              </div>
              <div><strong>${driver.contribution_value.toFixed(2)}</strong><div class="driver-subtle">${Math.round(driver.contribution_pct * 100)}%</div></div>
            </div>
          `
        )
        .join("")
    : `<div class="empty-state">No ranked drivers available.</div>`;

  const narrative = document.getElementById("narrative-box");
  if (!selected?.narrative) {
    narrative.innerHTML = `<div class="empty-state">No narrative available.</div>`;
  } else {
    const hypotheses = selected.narrative.hypotheses
      .map((item) => `<li><strong>${item.title}</strong>: ${item.basis} (${item.confidence})</li>`)
      .join("");
    const evidence = selected.narrative.evidence.map((item) => `<li>${item}</li>`).join("");
    narrative.innerHTML = `
      <p><strong>${selected.narrative.summary}</strong></p>
      <ul>${evidence}</ul>
      <p><strong>Hypotheses</strong></p>
      <ul>${hypotheses}</ul>
    `;
  }

  const recBox = document.getElementById("recommendations-box");
  recBox.innerHTML = selected?.recommendations?.length
    ? selected.recommendations
        .map(
          (rec) => `
            <div class="recommendation-card">
              <div class="recommendation-title">
                <span>${rec.title}</span>
                <span class="status-pill ${rec.approval_status}">${rec.approval_status}</span>
              </div>
              <p>${rec.description}</p>
              <div class="driver-subtle">Approvals: ${rec.approvals_required.join(", ")}</div>
              <div class="driver-subtle">Expected impact: ${formatImpact(rec.expected_impact_value, rec.expected_impact_unit)}</div>
              <div class="recommendation-actions">
                <button class="primary" data-action="approve" data-recommendation-id="${rec.id}" ${rec.approval_status !== "pending" ? "disabled" : ""}>Approve</button>
                <button class="ghost" data-action="decline" data-recommendation-id="${rec.id}" ${rec.approval_status !== "pending" ? "disabled" : ""}>Decline</button>
              </div>
            </div>
          `
        )
        .join("")
    : `<div class="empty-state">No playbook action matched this insight.</div>`;

  recBox.querySelectorAll("button[data-action]").forEach((button) => {
    button.addEventListener("click", async () => {
      const action = button.dataset.action;
      const recommendationId = Number(button.dataset.recommendationId);
      const actor = document.getElementById("actor-input").value || "demo.operator";
      const notes = action === "approve" ? "Approved from watchtower UI." : "Declined from watchtower UI.";
      await api(`/api/recommendations/${recommendationId}/${action}`, {
        method: "POST",
        body: JSON.stringify({ actor, notes }),
      });
      await loadDashboard(state.selectedInsightId);
    });
  });
}

function renderHistory() {
  const history = state.dashboard?.action_history || [];
  const historyBox = document.getElementById("history-box");
  if (!history.length) {
    historyBox.innerHTML = `<div class="empty-state">No decisions or outcomes yet.</div>`;
    return;
  }
  historyBox.innerHTML = history
    .map(
      (item) => `
        <div class="history-card">
          <strong>${item.title}</strong>
          <div class="status-pill ${item.approval_status}">${item.approval_status}</div>
          <div class="history-grid">
            <span>Expected</span><span>${formatImpact(item.expected_impact_value, item.expected_impact_unit)}</span>
            <span>Observed</span><span>${formatImpact(item.observed_impact_value, item.observed_impact_unit)}</span>
          </div>
        </div>
      `
    )
    .join("");
}

function renderEffectiveness() {
  const effectiveness = state.dashboard?.effectiveness || [];
  const box = document.getElementById("effectiveness-box");
  if (!effectiveness.length) {
    box.innerHTML = `<div class="empty-state">No measured outcomes yet.</div>`;
    return;
  }
  box.innerHTML = effectiveness
    .map(
      (item) => `
        <div class="effectiveness-card">
          <strong>${item.action_type}</strong>
          <div class="effectiveness-grid">
            <span>Recommended</span><span>${item.recommendations_count}</span>
            <span>Approved</span><span>${item.approvals_count}</span>
            <span>Measured</span><span>${item.outcomes_count}</span>
            <span>Score</span><span>${item.running_effectiveness_score.toFixed(2)}</span>
          </div>
        </div>
      `
    )
    .join("");
}

function render() {
  renderInsights();
  renderSelectedInsight();
  renderHistory();
  renderEffectiveness();
}

async function setup() {
  document.getElementById("refresh-button").addEventListener("click", async () => {
    setBusy(true, "Running the monitor and reloading the dashboard.");
    try {
      await api("/api/refresh", { method: "POST" });
      await loadDashboard(state.selectedInsightId);
    } finally {
      setBusy(false);
    }
  });

  document.getElementById("inject-button").addEventListener("click", async () => {
    setBusy(true, "Injecting a future week. This takes about 2 to 3 minutes because dbt reseeds and rebuilds the mart.");
    try {
      await api("/api/inject", {
        method: "POST",
        body: JSON.stringify({ days: 7, apply_approved_actions: true }),
      });
      await loadDashboard(state.selectedInsightId);
    } finally {
      setBusy(false);
    }
  });

  document.getElementById("reset-button").addEventListener("click", async () => {
    const confirmed = window.confirm("Reset the demo dataset and decision history?");
    if (!confirmed) return;
    setBusy(true, "Resetting the demo. This also takes a few minutes because the seed dataset is regenerated and dbt reruns.");
    try {
      await api("/api/reset", { method: "POST" });
      await loadDashboard();
    } finally {
      setBusy(false);
    }
  });

  await loadDashboard();
}

window.addEventListener("DOMContentLoaded", setup);
