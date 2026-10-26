const simInputs = [
    "requests",
    "cache",
    "simComplexity",
    "simQuality",
    "inputTokens",
    "outputTokens",
    "taskType"
];


const simValues = {

    requests:
        document.getElementById(
            "requestsOut"
        ),

    cache:
        document.getElementById(
            "cacheOut"
        ),

    complexity:
        document.getElementById(
            "complexityOut"
        ),

    simQuality:
        document.getElementById(
            "qualityOut"
        ),

    inputTokens:
        document.getElementById(
            "inputTokensOut"
        ),

    outputTokens:
        document.getElementById(
            "outputTokensOut"
        ),

    taskType:
        document.getElementById(
            "taskTypeOut"
        )
};


const simColors = {

    Small: "#61c6d5",

    Medium: "#73e2b2",

    Large: "#f4b860"
};


const taskLabels = {

    simple:
        "Simple",

    summarization:
        "Summarization",

    creative:
        "Creative",

    coding:
        "Coding",

    reasoning:
        "Reasoning"
};


let simTimer;

let simCharts = {};


function formatMoney(value) {

    return (
        "$"
        + Number(
            value || 0
        ).toFixed(4)
    );
}


function formatNumber(value) {

    return Number(
        value || 0
    ).toLocaleString();
}


function updateLabels() {

    simValues.requests.textContent =
        formatNumber(
            document.getElementById(
                "requests"
            ).value
        );


    simValues.cache.textContent =
        `${document.getElementById(
            "cache"
        ).value}%`;


    simValues.complexity.textContent =
        document.getElementById(
            "simComplexity"
        ).value;


    simValues.simQuality.textContent =
        document.getElementById(
            "simQuality"
        ).value;


    simValues.inputTokens.textContent =
        `${formatNumber(
            document.getElementById(
                "inputTokens"
            ).value
        )} tokens`;


    simValues.outputTokens.textContent =
        `${formatNumber(
            document.getElementById(
                "outputTokens"
            ).value
        )} tokens`;


    const task =
        document.getElementById(
            "taskType"
        ).value;


    simValues.taskType.textContent =
        taskLabels[task]
        || "Simple";
}


function showSimulationError(
    message
) {

    const element =
        document.getElementById(
            "simulatorError"
        );

    element.textContent =
        message;

    element.classList.remove(
        "hidden"
    );
}


function renderSimulation(
    result
) {

    const cost =
        result.cost;

    const routing =
        result.routing;

    const cache =
        result.cache;

    const capability =
        result.capability;

    const distribution =
        result.model_distribution;

    const inputs =
        result.inputs || {};


    // ========================================================
    // COST
    // ========================================================

    document.getElementById(
        "simBaseline"
    ).textContent =
        formatMoney(
            cost.baseline
        );


    document.getElementById(
        "simOptimized"
    ).textContent =
        formatMoney(
            cost.optimized
        );


    document.getElementById(
        "simSavings"
    ).textContent =
        formatMoney(
            cost.savings
        );


    document.getElementById(
        "simPercent"
    ).textContent =
        `${cost.savings_percentage}% reduction`;


    document.getElementById(
        "simCacheSavings"
    ).textContent =
        formatMoney(
            cost.cache_savings
        );


    // ========================================================
    // ROUTING
    // ========================================================

    document.getElementById(
        "simModel"
    ).textContent =
        routing.selected_tier
        || routing.selected_model.toUpperCase();


    document.getElementById(
        "simOllamaModel"
    ).textContent =
        routing.ollama_model
        || "--";


    document.getElementById(
        "simExecutionNode"
    ).textContent =
        routing.execution_node
        || "Local Ollama";


    document.getElementById(
        "simModelQuality"
    ).textContent =
        `${routing.quality} quality`;


    document.getElementById(
        "simRequiredCapability"
    ).textContent =
        routing.required_capability;


    document.getElementById(
        "simModelCapability"
    ).textContent =
        routing.capability;


    document.getElementById(
        "simInputCost"
    ).textContent =
        `$${Number(
            routing.input_cost_per_1k
        ).toFixed(2)}`;


    document.getElementById(
        "simOutputCost"
    ).textContent =
        `$${Number(
            routing.output_cost_per_1k
        ).toFixed(2)}`;


    document.getElementById(
        "simReason"
    ).textContent =
        routing.reason;


    // ========================================================
    // CACHE
    // ========================================================

    document.getElementById(
        "simHitRate"
    ).textContent =
        `${cache.hit_rate}%`;


    document.getElementById(
        "simHits"
    ).textContent =
        formatNumber(
            cache.hits
        );


    document.getElementById(
        "simMisses"
    ).textContent =
        formatNumber(
            cache.misses
        );


    document.getElementById(
        "simMissesCard"
    ).textContent =
        formatNumber(
            cache.misses
        );


    document.getElementById(
        "simDistributionTotal"
    ).textContent =
        formatNumber(
            cache.misses
        );


    // ========================================================
    // COST BREAKDOWN
    // ========================================================

    const breakdown =
        cost.optimized_breakdown;


    document.getElementById(
        "simTokenCost"
    ).textContent =
        formatMoney(
            breakdown.token_cost
        );


    document.getElementById(
        "simGpuCost"
    ).textContent =
        formatMoney(
            breakdown.gpu_cost
        );


    document.getElementById(
        "simInfraCost"
    ).textContent =
        formatMoney(
            breakdown.infrastructure_cost
        );


    document.getElementById(
        "simRuntime"
    ).textContent =
        `${Number(
            breakdown.runtime_seconds
        ).toFixed(4)} s`;


    // ========================================================
    // CAPABILITY
    // ========================================================

    document.getElementById(
        "simComplexityValue"
    ).textContent =
        capability.complexity;


    document.getElementById(
        "simQualityValue"
    ).textContent =
        capability.quality;


    document.getElementById(
        "simTaskDifficulty"
    ).textContent =
        taskLabels[
            capability.task_type
        ]
        || capability.task_type;


    document.getElementById(
        "simCapabilityValue"
    ).textContent =
        capability.required;


    renderCompare(
        cost,
        routing,
        cache,
        inputs,
        result.model_catalog
        || []
    );


    renderCostWasteSimulator(
        result
    );


    // ========================================================
    // COST CHART
    // ========================================================

    if (simCharts.cost) {

        simCharts.cost.destroy();
    }


    simCharts.cost =
        new Chart(
            document.getElementById(
                "simCostChart"
            ),
            {

                type: "bar",

                data: {

                    labels: [
                        "Estimated cost"
                    ],

                    datasets: [

                        {
                            label:
                                "Baseline",

                            data: [
                                cost.baseline
                            ],

                            backgroundColor:
                                "#718096",

                            borderRadius: 5
                        },

                        {
                            label:
                                "Optimized",

                            data: [
                                cost.optimized
                            ],

                            backgroundColor:
                                "#73e2b2",

                            borderRadius: 5
                        }

                    ]
                },

                options: {

                    responsive: true,

                    maintainAspectRatio:
                        false,

                    plugins: {

                        legend: {
                            position:
                                "bottom"
                        },

                        tooltip: {

                            callbacks: {

                                label:
                                    context =>
                                        `${context.dataset.label}: ${formatMoney(
                                            context.raw
                                        )}`
                            }
                        }
                    },

                    scales: {

                        x: {

                            grid: {
                                display:
                                    false
                            }
                        },

                        y: {

                            beginAtZero:
                                true,

                            ticks: {

                                callback:
                                    value =>
                                        "$"
                                        + Number(
                                            value
                                        ).toFixed(
                                            2
                                        )
                            }
                        }
                    }
                }
            }
        );


    // ========================================================
    // MODEL DISTRIBUTION
    // ========================================================

    if (simCharts.model) {

        simCharts.model.destroy();
    }


    const labels = [
        "Small",
        "Medium",
        "Large"
    ];


    simCharts.model =
        new Chart(
            document.getElementById(
                "simModelChart"
            ),
            {

                type:
                    "doughnut",

                data: {

                    labels:

                        labels,

                    datasets: [

                        {

                            data:

                                labels.map(
                                    label =>
                                        distribution[
                                            label
                                        ] || 0
                                ),

                            backgroundColor:

                                labels.map(
                                    label =>
                                        simColors[
                                            label
                                        ]
                                ),

                            borderWidth:
                                0
                        }

                    ]
                },

                options: {

                    cutout:
                        "76%",

                    plugins: {

                        legend: {
                            display:
                                false
                        }
                    }
                }
            }
        );


    // ========================================================
    // MODEL LEGEND
    // ========================================================

    const ollamaByLabel = {};

    (result.model_catalog || []).forEach(
        entry => {
            ollamaByLabel[
                entry.model.charAt(0).toUpperCase()
                + entry.model.slice(1)
            ] = entry.ollama_model;
        }
    );

    document.getElementById(
        "simModelLegend"
    ).innerHTML =

        labels.map(
            label => `

                <span
                    class="legend-row"
                >

                    <i
                        style="
                            background:
                            ${simColors[label]}
                        "
                    ></i>

                    ${label}${ollamaByLabel[label] ? ` &middot; ${ollamaByLabel[label]}` : ""}

                    <b>
                        ${formatNumber(
                            distribution[
                                label
                            ] || 0
                        )}
                    </b>

                </span>

            `
        ).join("");
}


/* ---------- Cost Waste Detector (Phase 12) ---------- */
function renderCostWasteSimulator(result) {
    const waste = result.cost_waste || {};
    const status = waste.optimization_status || 'unknown';

    // Update current decision
    const routing = result.routing || {};
    const cost = result.cost || {};

    const selectedModel = document.getElementById('cwSelectedModel');
    const selectedCapability = document.getElementById('cwSelectedCapability');
    const selectedCost = document.getElementById('cwSelectedCost');

    if (selectedModel) {
        selectedModel.textContent = (routing.selected_model || '--').charAt(0).toUpperCase() + (routing.selected_model || '--').slice(1);
    }
    if (selectedCapability) {
        selectedCapability.textContent = routing.capability || '--';
    }
    if (selectedCost) {
        selectedCost.textContent = formatMoney(cost.optimized || 0);
    }

    // Show appropriate result
    const rightSized = document.getElementById('cwRightSized');
    const cacheOptimized = document.getElementById('cwCacheOptimized');
    const potentialWaste = document.getElementById('cwPotentialWaste');
    const routingInconsistency = document.getElementById('cwRoutingInconsistency');

    // Hide all first
    if (rightSized) rightSized.classList.add('hidden');
    if (cacheOptimized) cacheOptimized.classList.add('hidden');
    if (potentialWaste) potentialWaste.classList.add('hidden');
    if (routingInconsistency) routingInconsistency.classList.add('hidden');

    if (status === 'cache_optimized') {
        if (cacheOptimized) cacheOptimized.classList.remove('hidden');
    } else if (status === 'routing_inconsistency') {
        if (routingInconsistency) {
            const reqCap = document.getElementById('cwReqCapabilityInconsistency');
            const selCap = document.getElementById('cwSelCapabilityInconsistency');
            if (reqCap) reqCap.textContent = `${waste.required_capability || '--'} / 100`;
            if (selCap) selCap.textContent = `${waste.selected_capability || '--'} / 100`;
            routingInconsistency.classList.remove('hidden');
        }
    } else if (status === 'potential_waste') {
        if (potentialWaste) {
            // Update potential waste details
            const reqCap = document.getElementById('cwRequiredCapability');
            const selCap = document.getElementById('cwSelectedCapabilityCompare');
            const recModel = document.getElementById('cwRecommendedModel');
            const recCap = document.getElementById('cwRecommendedCapability');
            const recCost = document.getElementById('cwRecommendedCost');
            const saving = document.getElementById('cwPotentialSaving');

            if (reqCap) reqCap.textContent = `${waste.required_capability || '--'} / 100`;
            if (selCap) selCap.textContent = `${waste.selected_capability || '--'} / 100`;
            if (recModel) {
                const rec = waste.recommended_model || '--';
                recModel.textContent = rec.charAt(0).toUpperCase() + rec.slice(1);
            }
            if (recCap) recCap.textContent = `${waste.recommended_capability || '--'} / 100`;
            if (recCost) recCost.textContent = formatMoney(waste.recommended_cost || 0);
            if (saving) saving.textContent = `${waste.potential_saving_percent || 0}%`;

            potentialWaste.classList.remove('hidden');
        }
    } else {
        // Right-sized or unknown
        if (rightSized) rightSized.classList.remove('hidden');
    }
}


function renderCompare(
    cost,
    routing,
    cache,
    inputs,
    modelCatalog
) {

    const base =
        cost.baseline_breakdown || {};

    const opt =
        cost.optimized_breakdown || {};

    const billedBaseline =
        Number(inputs.requests || 0);

    const billedOptimized =
        Number(cache.misses || 0);

    const catalogByModel = {};

    (modelCatalog || []).forEach(
        entry => {
            catalogByModel[entry.model] =
                entry;
        }
    );

    const baselineEntry =
        catalogByModel.large
        || {};

    const optimizedEntry =
        catalogByModel[routing.selected_model]
        || {};

    document.getElementById(
        "cmpBaselineModel"
    ).textContent =
        `${baselineEntry.tier || "Expensive"}`
        + ` · ${baselineEntry.ollama_model || "deepseek-r1:7b"}`;

    document.getElementById(
        "cmpOptimizedModel"
    ).textContent =
        `${routing.selected_tier
            || routing.selected_model.toUpperCase()}`
        + ` · ${routing.ollama_model || "--"}`;

    document.getElementById(
        "cmpBaselineRequests"
    ).textContent =
        formatNumber(billedBaseline);

    document.getElementById(
        "cmpOptimizedRequests"
    ).textContent =
        formatNumber(billedOptimized);

    document.getElementById(
        "cmpBaselineInput"
    ).textContent =
        formatNumber(inputs.input_tokens);

    document.getElementById(
        "cmpOptimizedInput"
    ).textContent =
        formatNumber(inputs.input_tokens);

    document.getElementById(
        "cmpBaselineOutput"
    ).textContent =
        formatNumber(inputs.output_tokens);

    document.getElementById(
        "cmpOptimizedOutput"
    ).textContent =
        formatNumber(inputs.output_tokens);

    document.getElementById(
        "cmpBaselineToken"
    ).textContent =
        formatMoney(
            Number(base.token_cost || 0)
            * billedBaseline
        );

    document.getElementById(
        "cmpOptimizedToken"
    ).textContent =
        formatMoney(
            Number(opt.token_cost || 0)
            * billedOptimized
        );

    document.getElementById(
        "cmpBaselineRuntime"
    ).textContent =
        `${Number(
            Number(base.runtime_seconds || 0)
            * billedBaseline
        ).toFixed(2)} s`;

    document.getElementById(
        "cmpOptimizedRuntime"
    ).textContent =
        `${Number(
            Number(opt.runtime_seconds || 0)
            * billedOptimized
        ).toFixed(2)} s`;

    document.getElementById(
        "cmpBaselineGpu"
    ).textContent =
        formatMoney(
            Number(base.gpu_cost || 0)
            * billedBaseline
        );

    document.getElementById(
        "cmpOptimizedGpu"
    ).textContent =
        formatMoney(
            Number(opt.gpu_cost || 0)
            * billedOptimized
        );

    document.getElementById(
        "cmpBaselineInfra"
    ).textContent =
        formatMoney(
            Number(base.infrastructure_cost || 0)
            * billedBaseline
        );

    document.getElementById(
        "cmpOptimizedInfra"
    ).textContent =
        formatMoney(
            Number(opt.infrastructure_cost || 0)
            * billedOptimized
        );

    document.getElementById(
        "cmpBaselineTotal"
    ).textContent =
        formatMoney(cost.baseline);

    document.getElementById(
        "cmpOptimizedTotal"
    ).textContent =
        formatMoney(cost.optimized);

    document.getElementById(
        "simCompareBadge"
    ).textContent =
        `${cost.savings_percentage}% saved`;

    /* Phase 13 — 3D duel cards (same real simulation values as the table) */
    const duelBaselineName =
        document.getElementById("duelBaselineName");

    const duelBaselineOllama =
        document.getElementById("duelBaselineOllama");

    const duelBaselineCost =
        document.getElementById("duelBaselineCost");

    const duelBaselineBilled =
        document.getElementById("duelBaselineBilled");

    const duelOptimizedName =
        document.getElementById("duelOptimizedName");

    const duelOptimizedOllama =
        document.getElementById("duelOptimizedOllama");

    const duelOptimizedCost =
        document.getElementById("duelOptimizedCost");

    const duelOptimizedBilled =
        document.getElementById("duelOptimizedBilled");

    const duelSavingTotal =
        document.getElementById("duelSavingTotal");

    if (duelBaselineName) {
        duelBaselineName.textContent =
            baselineEntry.tier || "Always Large";
    }

    if (duelBaselineOllama) {
        duelBaselineOllama.textContent =
            baselineEntry.ollama_model
            || "deepseek-r1:7b";
    }

    if (duelBaselineCost) {
        duelBaselineCost.textContent =
            formatMoney(cost.baseline);
    }

    if (duelBaselineBilled) {
        duelBaselineBilled.textContent =
            formatNumber(billedBaseline);
    }

    if (duelOptimizedName) {
        duelOptimizedName.textContent =
            routing.selected_tier
            || (routing.selected_model
                || "--").toUpperCase();
    }

    if (duelOptimizedOllama) {
        duelOptimizedOllama.textContent =
            routing.ollama_model
            || "--";
    }

    if (duelOptimizedCost) {
        duelOptimizedCost.textContent =
            formatMoney(cost.optimized);
    }

    if (duelOptimizedBilled) {
        duelOptimizedBilled.textContent =
            formatNumber(billedOptimized);
    }

    if (duelSavingTotal) {
        duelSavingTotal.textContent =
            formatMoney(cost.savings);
    }
}


async function runSimulation() {

    updateLabels();


    document.getElementById(
        "simulatorStatus"
    ).textContent =
        "Calculating...";


    document.getElementById(
        "simulatorError"
    ).classList.add(
        "hidden"
    );


    try {

        const response =
            await fetch(
                "/api/simulate",
                {

                    method:
                        "POST",

                    headers: {

                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify({

                            requests:
                                +document.getElementById(
                                    "requests"
                                ).value,

                            cache_hit_rate:
                                +document.getElementById(
                                    "cache"
                                ).value,

                            complexity:
                                +document.getElementById(
                                    "simComplexity"
                                ).value,

                            required_quality:
                                +document.getElementById(
                                    "simQuality"
                                ).value,

                            input_tokens:
                                +document.getElementById(
                                    "inputTokens"
                                ).value,

                            output_tokens:
                                +document.getElementById(
                                    "outputTokens"
                                ).value,

                            task_type:
                                document.getElementById(
                                    "taskType"
                                ).value
                        })
                }
            );


        const result =
            await response.json();


        if (
            !response.ok
            ||
            result.success === false
        ) {

            throw new Error(
                result.error
                ||
                "Simulation failed."
            );
        }


        renderSimulation(
            result
        );

    }

    catch (error) {

        showSimulationError(
            error.message
            ||
            "The simulation could not be calculated."
        );

    }

    finally {

        document.getElementById(
            "simulatorStatus"
        ).textContent =
            "";
    }
}


function scheduleSimulation() {

    updateLabels();

    clearTimeout(
        simTimer
    );

    simTimer =
        setTimeout(
            runSimulation,
            220
        );
}


simInputs.forEach(
    id => {

        const element =
            document.getElementById(
                id
            );


        element.addEventListener(
            "input",
            scheduleSimulation
        );


        element.addEventListener(
            "change",
            scheduleSimulation
        );
    }
);


updateLabels();

runSimulation();