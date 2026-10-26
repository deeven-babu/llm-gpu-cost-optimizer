import re

with open('static/js/simulator.js', 'r') as f:
    content = f.read()

# Add renderCostWasteSimulator call after renderCapabilityAnalysis
content = content.replace(
    '        renderCapabilityAnalysis(result); renderSimulationCharts(result);',
    '        renderCapabilityAnalysis(result); renderCostWasteSimulator(result); renderSimulationCharts(result);'
)

with open('static/js/simulator.js', 'w') as f:
    f.write(content)

print('done')