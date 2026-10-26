from app import app
from utils.auth import DEMO_USERS
from utils.database import get_recent_requests, get_cost_waste_statistics

out = []
app.config['TESTING'] = True
with app.test_client() as c:
    with c.session_transaction() as s:
        s['user'] = DEMO_USERS['manager']
    d = c.get('/api/dashboard').get_json()
    cw = d['cost_waste']
    out.append('ALL-TIME dashboard cost_waste:')
    for k in ['total_analyzed', 'right_sized_count', 'cache_optimized_count',
              'potential_waste_requests', 'estimated_avoidable_cost',
              'routing_inconsistency_count']:
        out.append('  %s = %s' % (k, cw.get(k)))
    out.append('recent_requests: %d' % len(d.get('recent_requests', [])))
    out.append('--- compare to get_cost_waste_statistics(get_recent_requests(100)) (all-time) ---')
    s2 = get_cost_waste_statistics(get_recent_requests(100))
    for k in ['total_analyzed', 'right_sized_count', 'cache_optimized_count',
              'potential_waste_requests', 'routing_inconsistency_count']:
        out.append('  %s = %s' % (k, s2.get(k)))
    out.append('--- /api/history checks optimization_status? ---')
    h = c.get('/api/history?limit=100').get_json()
    sample = h['requests'][0] if h['requests'] else {}
    out.append('history[0] keys sample: %s' % sorted(sample.keys()))
    out.append('history[0] optimization_status: %s' % sample.get('optimization_status'))
    out.append('history[0] required_capability: %s' % sample.get('required_capability'))
    out.append('history[0] required_quality: %s' % sample.get('required_quality'))
open(r'C:\Users\deeve\LLMGPU\_diag_dashboard.txt', 'w').write(chr(10).join(out))
print('wrote', len(out))
