import re

with open('static/js/dashboard.js', 'r') as f:
    content = f.read()

# Add renderCostWaste call after renderKpis
content = content.replace(
    'renderSession(data); renderKpis(data); renderCharts(data, history);',
    'renderSession(data); renderKpis(data); renderCostWaste(data); renderCharts(data, history);'
)

with open('static/js/dashboard.js', 'w') as f:
    f.write(content)

print('done')