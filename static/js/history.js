const searchInput = document.getElementById('historySearch');
const modelFilter = document.getElementById('modelFilter');
const cacheFilter = document.getElementById('cacheFilter');
const optimizationFilter = document.getElementById('optimizationFilter');
const roleFilter = document.getElementById('roleFilter');
const rows = [...document.querySelectorAll('#historyRows tr')];
function filterHistory() { const query = searchInput.value.trim().toLowerCase(); const model = modelFilter.value; const cache = cacheFilter.value; const optimization = optimizationFilter ? optimizationFilter.value : 'all'; const role = roleFilter ? roleFilter.value : 'all'; let visible = 0; rows.forEach(row => { const rowRole = (row.dataset.role || 'legacy').toLowerCase(); const rowOptimization = (row.dataset.optimization || 'unknown').toLowerCase(); const matches = (!query || row.dataset.prompt.includes(query)) && (model === 'all' || row.dataset.model === model) && (cache === 'all' || row.dataset.cache === cache) && (optimization === 'all' || rowOptimization === optimization) && (role === 'all' || rowRole === role); row.classList.toggle('filtered-out', !matches); if (matches) visible += 1; }); document.getElementById('recordCount').textContent = `${visible} records`; document.getElementById('historyEmpty').classList.toggle('hidden', visible > 0); document.getElementById('historyTable').classList.toggle('hidden', visible === 0); }
[searchInput, modelFilter, cacheFilter, optimizationFilter, roleFilter].forEach(control => { if (control) control.addEventListener('input', filterHistory); });
