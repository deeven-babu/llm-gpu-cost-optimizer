const dashboardState = { charts: {} };
const chartColors = { green: '#73e2b2', cyan: '#61c6d5', gold: '#f4b860', muted: '#718096', grid: 'rgba(148,163,184,.10)' };
Chart.defaults.font.family = 'DM Sans'; Chart.defaults.color = chartColors.muted; Chart.defaults.borderColor = chartColors.grid;
const money = value => '$' + Number(value || 0).toFixed(4);
const pct = value => Number(value || 0).toFixed(1) + '%';
const moneyFull = value => '$' + Number(value || 0).toFixed(6);
const seconds = value => { const v = Number(value || 0); if (v >= 60) return (v / 60).toFixed(2) + ' min'; return v.toFixed(2) + ' s'; };
const compact = value => Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 });
const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[char]));

function setText(id, value) { const element = document.getElementById(id); if (element) element.textContent = value; }
function showError(message) { const element = document.getElementById('dashboardError'); element.textContent = message; element.classList.remove('hidden'); }
function modelBadge(model) { const name = String(model || '').toLowerCase(); return `<span class="model-pill ${name}"><i></i>${escapeHtml(name.toUpperCase())}</span>`; }
function cacheBadge(hit) { return `<span class="status ${hit ? 'hit' : 'miss'}">${hit ? 'HIT' : 'MISS'}</span>`; }

function renderKpis(data) {
  setText('kpiRequests', data.total_requests); setText('kpiHitRate', pct(data.cache_hit_rate));
  setText('kpiHits', `${data.cache_hits} hits / ${data.cache_misses} misses`); setText('kpiOptimized', money(data.total_optimized_cost));
  setText('kpiBaseline', money(data.total_baseline_cost)); setText('kpiSavings', money(data.total_savings)); setText('kpiSavingsPct', pct(data.savings_percentage));
  setText('costSavingsBadge', `${pct(data.savings_percentage)} saved`); setText('cacheRateBadge', pct(data.cache_hit_rate)); setText('modelTotal', data.total_requests);
  setText('kpiGpuRuntime', seconds(data.total_runtime_seconds));
  setText('kpiGpuCost', moneyFull(data.total_gpu_cost));
  setText('kpiInfra', moneyFull(data.total_infrastructure_cost));
  setText('kpiTokens', compact((data.total_input_tokens || 0) + (data.total_output_tokens || 0)));
  setText('kpiTokensSplit', `${compact(data.total_input_tokens)} input / ${compact(data.total_output_tokens)} output`);
  setText('kpiAvgCost', money(Number(data.average_cost_per_request || 0)));
  setText('kpiAvgSavings', money(Number(data.average_savings_per_request || 0)));
  setText('kpiAvgComplexity', Number(data.average_complexity || 0).toFixed(2));
  setText('kpiAvgCapability', Number(data.average_required_capability || 0).toFixed(2));
  setText('impactSavings', money(Number(data.total_savings || 0)));
  setText('impactHitRate', pct(Number(data.cache_hit_rate || 0)));
  setText('impactAvgCost', money(Number(data.average_cost_per_request || 0)));
  const impactSection = document.getElementById('routerImpact');
  if (impactSection) impactSection.style.display = Number(data.total_requests || 0) > 0 ? '' : 'none';
  const empty = document.getElementById('dashboardEmpty');
  if (empty) empty.classList.toggle('hidden', Number(data.total_requests || 0) > 0);

  /* Phase 13 — staggered pop on the KPI cards (visual only, real values already set) */
  document.querySelectorAll('.kpi-row .kpi-card').forEach((card, i) => {
    card.classList.remove('kpi-pop');
    card.style.animationDelay = `${i * 70}ms`;
    void card.offsetWidth;
    card.classList.add('kpi-pop');
  });
}

/* ---------- Cost Waste Detector (Phase 12) ---------- */
function renderCostWaste(data) {
  const waste = data.cost_waste || {};
  const empty = document.getElementById('costWasteEmpty');
  const content = document.getElementById('costWasteContent');

  /* Phase 13 — Cost Waste Detector visual states (real analytics only) */
  const wastePanel = document.getElementById('costWastePanel');
  const wasteWarning = document.getElementById('wasteWarning');
  const wasteWarningText = document.getElementById('wasteWarningText');
  const wasteCount = Number(waste.potential_waste_requests || 0);
  const wasteCost = Number(waste.estimated_avoidable_cost || 0);
  const wasteAvg = Number(waste.average_potential_saving_percent || 0);
  if (wastePanel) wastePanel.classList.toggle('has-waste', wasteCount > 0);
  if (wasteWarning) {
    if (wasteCount > 0) {
      if (wasteWarningText) {
        wasteWarningText.textContent = `${wasteCount} request${wasteCount === 1 ? '' : 's'} may be over-provisioned · ${moneyFull(wasteCost)} avoidable · ${pct(wasteAvg)} average potential saving`;
      }
      wasteWarning.classList.remove('hidden');
    } else {
      wasteWarning.classList.add('hidden');
    }
  }

  const totalAnalyzed = waste.total_analyzed || 0;
  if (totalAnalyzed === 0) {
    if (empty) empty.classList.remove('hidden');
    if (content) content.classList.add('hidden');
    return;
  }

  if (empty) empty.classList.add('hidden');
  if (content) content.classList.remove('hidden');

  setText('wasteOverProvisioned', waste.potential_waste_requests || 0);
  setText('wasteAvoidableCost', moneyFull(waste.estimated_avoidable_cost || 0));
  setText('wasteAvgSaving', pct(waste.average_potential_saving_percent || 0));

  const pattern = waste.biggest_waste_pattern;
  const patternEl = document.getElementById('wastePattern');
  if (pattern && patternEl) {
    setText('wastePatternLabel', pattern.label || '--');
    setText('wastePatternDetail', `${pattern.count || 0} requests, ${pattern.average_saving_percent || 0}% avg saving`);
    patternEl.classList.remove('hidden');
  } else if (patternEl) {
    patternEl.classList.add('hidden');
  }

  setText('wasteRightSized', `${waste.right_sized_count || 0} right-sized`);
  setText('wasteCacheOptimized', `${waste.cache_optimized_count || 0} cache optimized`);

  const inconsistency = waste.routing_inconsistency_count || 0;
  const inconsistencyEl = document.getElementById('wasteInconsistency');
  if (inconsistencyEl) {
    if (inconsistency > 0) {
      inconsistencyEl.textContent = `${inconsistency} routing inconsistencies`;
      inconsistencyEl.classList.remove('hidden');
    } else {
      inconsistencyEl.classList.add('hidden');
    }
  }
}

function renderCharts(data, history) {
  const distribution = data.model_distribution || {}; const modelLabels = ['small', 'medium', 'large'];
  const modelValues = modelLabels.map(name => distribution[`${name}_count`] || 0);
  dashboardState.charts.cost?.destroy(); dashboardState.charts.model?.destroy(); dashboardState.charts.cache?.destroy(); dashboardState.charts.savings?.destroy();
  dashboardState.charts.cost = new Chart(document.getElementById('costChart'), { type: 'bar', data: { labels: ['Estimated cost'], datasets: [{ label: 'Baseline', data: [data.total_baseline_cost || 0], backgroundColor: chartColors.muted, borderRadius: 5 }, { label: 'Optimized', data: [data.total_optimized_cost || 0], backgroundColor: chartColors.green, borderRadius: 5 }] }, options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom', labels: { usePointStyle: true, boxWidth: 7 } }, tooltip: { callbacks: { label: context => `${context.dataset.label}: ${money(context.raw)}` } } }, scales: { x: { grid: { display: false } }, y: { beginAtZero: true, ticks: { callback: value => '$' + Number(value).toFixed(2) } } } } });
  const nonzeroModels = modelLabels.map(name => name.title ? name : name).filter((_, index) => modelValues[index] > 0);
  dashboardState.charts.model = new Chart(document.getElementById('modelChart'), { type: 'doughnut', data: { labels: modelLabels.map(name => name[0].toUpperCase() + name.slice(1)), datasets: [{ data: modelValues, backgroundColor: [chartColors.cyan, chartColors.green, chartColors.gold], borderWidth: 0 }] }, options: { cutout: '76%', plugins: { legend: { display: false } } } });
  const ollamaByModel = {}; const nodeByModel = {}; const tierByModel = {};
  (data.model_catalog || []).forEach(entry => { ollamaByModel[entry.model] = entry.ollama_model; nodeByModel[entry.model] = entry.execution_node || 'Local Laptop'; tierByModel[entry.model] = entry.tier || ''; });
  (data.models || []).forEach(entry => { if (entry.ollama_model) { ollamaByModel[String(entry.model).toLowerCase()] = entry.ollama_model; nodeByModel[String(entry.model).toLowerCase()] = entry.execution_node || 'Local Laptop'; tierByModel[String(entry.model).toLowerCase()] = entry.tier || ''; } });
  const legendTotal = modelValues.reduce((a, b) => a + b, 0) || 1;
  document.getElementById('modelLegend').innerHTML = modelLabels.map((name, index) => {
    const ollama = ollamaByModel[name] || '';
    const tier = tierByModel[name] || '';
    const node = nodeByModel[name] || 'Local Laptop';
    return `<span class="legend-row"><i style="background:${[chartColors.cyan, chartColors.green, chartColors.gold][index]}"></i><span><strong>${tier}</strong> ${ollama}<br><small>${node}</small></span><b>${modelValues[index]} (${Math.round(modelValues[index] / legendTotal * 100)}%)</b></span>`;
  }).join('');
  dashboardState.charts.cache = new Chart(document.getElementById('cacheChart'), { type: 'bar', data: { labels: ['Requests'], datasets: [{ label: 'Cache hits', data: [data.cache_hits || 0], backgroundColor: chartColors.green, borderRadius: 4 }, { label: 'Cache misses', data: [data.cache_misses || 0], backgroundColor: chartColors.cyan, borderRadius: 4 }] }, options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom', labels: { usePointStyle: true, boxWidth: 7 } } }, scales: { x: { stacked: true, grid: { display: false } }, y: { stacked: true, beginAtZero: true } } } });
  const ordered = [...history].reverse(); let cumulative = 0; const cumulativeValues = ordered.map(row => { cumulative += Number(row.savings || 0); return Number(cumulative.toFixed(6)); });
  const trendEmpty = document.getElementById('trendEmpty'); const trendWrap = document.getElementById('trendWrap');
  if (!ordered.length) { trendEmpty.classList.remove('hidden'); trendWrap.classList.add('hidden'); } else { trendEmpty.classList.add('hidden'); trendWrap.classList.remove('hidden'); dashboardState.charts.savings = new Chart(document.getElementById('savingsChart'), { type: 'line', data: { labels: ordered.map((_, index) => `#${index + 1}`), datasets: [{ label: 'Cumulative savings', data: cumulativeValues, borderColor: chartColors.green, backgroundColor: 'rgba(115,226,178,.12)', fill: true, tension: .35, pointRadius: 3 }] }, options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false }, tooltip: { callbacks: { label: context => money(context.raw) } } }, scales: { x: { grid: { display: false } }, y: { beginAtZero: true, ticks: { callback: value => '$' + Number(value).toFixed(2) } } } } }); }

  /* Phase 13 — chart entrance state (visual only) */
  document.querySelectorAll('.chart-grid .chart-panel').forEach(panel => panel.classList.add('charted'));
}

/* ---------- AI Cost Efficiency (Phase 13 — real analytics only) ----------
   The ring visualizes data.savings_percentage exactly as computed by the
   existing cost engine (estimated savings vs the always-Large baseline).
   No new formula is introduced here. */
function renderEfficiency(data) {
  const savingsPct = Math.max(0, Math.min(100, Number(data.savings_percentage || 0)));
  const cacheRate = Math.max(0, Math.min(100, Number(data.cache_hit_rate || 0)));
  const ring = document.getElementById('efficiencyRing');
  if (ring) ring.style.setProperty('--eff', String(savingsPct));
  setText('efficiencyScore', `${savingsPct.toFixed(1)}%`);
  setText('effSavings', money(data.total_savings));
  setText('effCacheRate', pct(cacheRate));
  const bar = document.getElementById('effCacheBar');
  if (bar) bar.style.width = `${cacheRate}%`;
}

function roleBadge(role) {
  const name = String(role || 'Legacy').toLowerCase();
  return `<span class="role-tag ${escapeHtml(name)}">${escapeHtml((role || 'Legacy').toUpperCase())}</span>`;
}

function renderByUser(byUser) {
  const rows = document.getElementById('byUserRows'); const empty = document.getElementById('byUserEmpty'); const wrap = document.getElementById('byUserTableWrap');
  if (!byUser || !byUser.length) { empty.classList.remove('hidden'); wrap.classList.add('hidden'); return; }
  empty.classList.add('hidden'); wrap.classList.remove('hidden'); rows.innerHTML = byUser.map(item => `<tr><td>${escapeHtml(item.username || 'Unknown / Legacy')}</td><td>${roleBadge(item.role)}</td><td>${item.request_count}</td><td>${money(Number(item.total_cost || 0))}</td><td class="saved">${money(Number(item.total_savings || 0))}</td><td>${Number(item.avg_complexity || 0).toFixed(2)}</td></tr>`).join('');
}

function renderHistory(history) {
  const rows = document.getElementById('historyRows'); const empty = document.getElementById('historyEmpty'); const wrap = document.getElementById('historyTableWrap');
  if (!history.length) { empty.classList.remove('hidden'); wrap.classList.add('hidden'); return; }
  empty.classList.add('hidden'); wrap.classList.remove('hidden'); rows.innerHTML = history.slice(0, 10).map(item => `<tr><td>${escapeHtml(item.created_at || '--')}</td><td>${escapeHtml(item.username || 'Unknown / Legacy')}</td><td class="prompt-cell" title="${escapeHtml(item.prompt)}">${escapeHtml(item.prompt)}</td><td><span class="task-tag">${escapeHtml(item.task_type)}</span></td><td>${item.complexity}</td><td>${item.required_quality}</td><td>${modelBadge(item.selected_model)}</td><td>${escapeHtml(item.selected_tier || '--')}</td><td>${escapeHtml(item.ollama_model || '--')}</td><td>${cacheBadge(Boolean(item.cache_hit))}</td><td>${money(item.optimized_cost)}</td><td>${money(item.baseline_cost)}</td><td class="saved">${money(item.savings)}</td></tr>`).join('');
}

async function loadDashboard() {
  const refresh = document.getElementById('refreshDashboard'); if (refresh) refresh.classList.add('is-loading');
  try { const [dashboardResponse, historyResponse] = await Promise.all([fetch('/api/dashboard'), fetch('/api/history?limit=100')]); if (!dashboardResponse.ok || !historyResponse.ok) throw new Error('Dashboard data could not be loaded.'); const data = await dashboardResponse.json(); const historyPayload = await historyResponse.json(); if (data.success === false || historyPayload.success === false) throw new Error('The analytics API returned an error.'); const history = data.recent_requests || historyPayload.requests || []; renderSession(data); renderKpis(data); renderCostWaste(data); renderEfficiency(data); renderCharts(data, history); renderHistory(history); renderByUser(data.requests_by_user); document.getElementById('lastUpdated').textContent = `Updated ${new Date().toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'})}`; } catch (error) { showError(error.message || 'Dashboard data could not be loaded.'); document.querySelectorAll('.chart-panel canvas').forEach(canvas => canvas.closest('.chart-wrap, .donut-wrap').classList.add('hidden')); } finally { if (refresh) refresh.classList.remove('is-loading'); }
}
loadDashboard();
document.getElementById('refreshDashboard')?.addEventListener('click', loadDashboard);

/* ---------- Analytics session (Phase 11) ---------- */
function renderSession(data) {
  const label = document.getElementById('sessionLabelText');
  if (!label) return;
  const start = data.analytics_session_start;
  if (!start) { label.textContent = 'All-time analytics'; return; }
  const parsed = new Date(String(start).replace(' ', 'T') + 'Z');
  label.textContent = 'Analytics since ' + (isNaN(parsed)
    ? start
    : parsed.toLocaleString([], { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' }));
}

const sessionModal = document.getElementById('sessionModal');
const sessionToast = document.getElementById('sessionToast');
const newSessionButton = document.getElementById('newSessionButton');
const confirmSessionReset = document.getElementById('confirmSessionReset');
const cancelSessionReset = document.getElementById('cancelSessionReset');
let toastTimer = null;

function closeSessionModal() { sessionModal?.classList.add('hidden'); }

function showSessionToast() {
  if (!sessionToast) return;
  sessionToast.classList.remove('hidden');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => sessionToast.classList.add('hidden'), 4000);
}

newSessionButton?.addEventListener('click', () => {
  sessionModal?.classList.remove('hidden');
  confirmSessionReset?.focus();
});

cancelSessionReset?.addEventListener('click', closeSessionModal);

sessionModal?.addEventListener('click', (event) => {
  if (event.target === sessionModal) closeSessionModal();
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') closeSessionModal();
});

confirmSessionReset?.addEventListener('click', async () => {
  if (confirmSessionReset.classList.contains('is-loading')) return;
  confirmSessionReset.classList.add('is-loading');
  try {
    const response = await fetch('/api/analytics/new-session', { method: 'POST' });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.success === false) throw new Error(payload.error || 'Could not start a new analytics session.');
    closeSessionModal();
    showSessionToast();
    const kpis = document.querySelector('.kpi-row');
    if (kpis) { kpis.classList.remove('dash-pulse'); void kpis.offsetWidth; kpis.classList.add('dash-pulse'); }
    await loadDashboard();
  } catch (sessionError) {
    showError(sessionError.message || 'Could not start a new analytics session.');
    closeSessionModal();
  } finally {
    confirmSessionReset.classList.remove('is-loading');
  }
});
