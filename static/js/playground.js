const promptInput = document.getElementById("prompt");
const qualityInput = document.getElementById("quality");
const qualityValue = document.getElementById("qualityValue");
const optimizeButton = document.getElementById("optimizeButton");
const errorMessage = document.getElementById("errorMessage");

const processing = document.getElementById("aiProcessingSection");
const resultPanel = document.getElementById("resultPanel");
const responsePanel = document.getElementById("responsePanel");
const flowViz = document.getElementById("flowViz");
const successMessage = document.getElementById("successMessage");

const formatMoney = (value) => {
    return `$${Number(value || 0).toFixed(4)}`;
};


/* =========================================================
   BASIC UI
   ========================================================= */

function setText(id, value) {
    const element = document.getElementById(id);

    if (element) {
        element.textContent =
            value === undefined || value === null
                ? "--"
                : String(value);
    }
}


function showError(message) {
    if (!errorMessage) {
        return;
    }

    errorMessage.textContent = message;
    errorMessage.classList.remove("hidden");
}


function hideError() {
    if (errorMessage) {
        errorMessage.classList.add("hidden");
        errorMessage.textContent = "";
    }
}


function setLoading(loading) {
    if (!optimizeButton) {
        return;
    }

    optimizeButton.disabled = loading;

    if (loading) {
        optimizeButton.innerHTML = `
            <span>Optimizing</span>
            <i class="bi bi-arrow-repeat btn-spin"></i>
        `;
    } else {
        optimizeButton.innerHTML = `
            <span>Optimize</span>
            <i class="bi bi-arrow-up"></i>
        `;
    }
}


function hideResults() {
    if (resultPanel) {
        resultPanel.classList.add("hidden");
    }

    if (responsePanel) {
        responsePanel.classList.add("hidden");
    }

    if (flowViz) {
        flowViz.classList.add("hidden");
    }

    if (successMessage) {
        successMessage.classList.add("hidden");
    }
}


function startProcessing() {
    if (processing) {
        processing.classList.remove("hidden");
        processing.setAttribute("aria-busy", "true");
    }
}


function stopProcessing() {
    if (processing) {
        processing.classList.add("hidden");
        processing.removeAttribute("aria-busy");
    }
}


/* =========================================================
   PROMPT COUNTER
   ========================================================= */

function updatePromptCounter() {
    const counter =
        document.getElementById("promptCounter");

    if (!counter || !promptInput) {
        return;
    }

    counter.textContent =
        `${promptInput.value.length.toLocaleString()} characters`;
}


/* =========================================================
   QUALITY
   ========================================================= */

if (qualityInput) {
    qualityInput.addEventListener("input", () => {
        if (qualityValue) {
            qualityValue.textContent =
                qualityInput.value;
        }
    });
}


/* =========================================================
   CLEAR
   ========================================================= */

const clearPrompt =
    document.getElementById("clearPrompt");

if (clearPrompt) {
    clearPrompt.addEventListener("click", () => {
        if (promptInput) {
            promptInput.value = "";
            updatePromptCounter();
            promptInput.focus();
        }
    });
}


/* =========================================================
   ROUTING VISUAL
   ========================================================= */

function updateRoutingVisual(model) {
    const nodes =
        document.querySelectorAll(
            "#flowViz .fv-node[data-model]"
        );

    nodes.forEach((node) => {
        const selected =
            node.dataset.model === model;

        node.classList.toggle(
            "hot",
            selected
        );

        node.classList.toggle(
            "dim",
            Boolean(model) && !selected
        );
    });
}


/* =========================================================
   RENDER RESPONSE
   ========================================================= */

function renderResult(data) {

    const analysis =
        data.analysis || {};

    const routing =
        data.routing || {};

    const cost =
        data.cost || {};

    const breakdown =
        cost.optimized_breakdown || {};

    const cache =
        data.cache || {};


    /* -----------------------------------------------------
       Analysis
       ----------------------------------------------------- */

    setText(
        "analysisTokens",
        analysis.token_estimate
    );

    setText(
        "analysisInputTokens",
        Number(
            analysis.input_token_estimate || 0
        ).toLocaleString()
    );

    setText(
        "analysisOutputTokens",
        Number(
            analysis.output_token_estimate || 0
        ).toLocaleString()
    );

    setText(
        "analysisTask",
        analysis.task_type
    );

    setText(
        "analysisComplexity",
        `${analysis.complexity} (${analysis.complexity_score} / 100)`
    );

    setText(
        "analysisConfidence",
        analysis.ml_confidence !== undefined
            ? `${(
                Number(analysis.ml_confidence) * 100
            ).toFixed(1)}% ML`
            : "ML"
    );

    setText(
        "analysisQuality",
        `${analysis.quality} (${analysis.required_quality})`
    );

    setText(
        "analysisCapability",
        `${analysis.required_capability} / 100`
    );


    /* -----------------------------------------------------
       Routing
       ----------------------------------------------------- */

    setText(
        "routeModel",
        routing.selected_model
            ? routing.selected_model.toUpperCase()
            : "--"
    );

    setText(
        "routeCapability",
        `${routing.model_capability || routing.capability || "--"} / 100`
    );

    setText(
        "routeTier",
        routing.selected_tier || "--"
    );

    setText(
        "routeOllamaModel",
        routing.ollama_model || "--"
    );

    setText(
        "routeExecution",
        routing.execution_node || "Local Laptop"
    );

    setText(
        "routeReason",
        routing.routing_reason ||
        routing.reason ||
        "--"
    );


    /* -----------------------------------------------------
       Cache
       ----------------------------------------------------- */

    const cacheResult =
        document.getElementById("cacheResult");

    if (cacheResult) {

        if (cache.hit) {
            cacheResult.innerHTML = `
                <span class="status hit">
                    <i class="bi bi-stars"></i>
                    CACHE HIT
                </span>
            `;
        } else {
            cacheResult.innerHTML = `
                <span class="status miss">
                    CACHE MISS
                </span>
            `;
        }
    }


    /* -----------------------------------------------------
       Cost
       ----------------------------------------------------- */

    setText(
        "costOptimized",
        formatMoney(cost.optimized)
    );

    setText(
        "costBaseline",
        formatMoney(cost.baseline)
    );

    setText(
        "costSavings",
        formatMoney(cost.savings)
    );

    setText(
        "costPercent",
        `${cost.savings_percentage || 0}%`
    );

    setText(
        "costGpuRuntime",
        `${Number(
            breakdown.runtime_seconds || 0
        ).toFixed(4)} s`
    );

    setText(
        "costGpuCost",
        formatMoney(
            breakdown.gpu_cost
        )
    );

    setText(
        "costTokenCost",
        formatMoney(
            breakdown.token_cost
        )
    );

    setText(
        "costInfra",
        formatMoney(
            breakdown.infrastructure_cost
        )
    );


    /* -----------------------------------------------------
       Cost meter
       ----------------------------------------------------- */

    setText(
        "costMeterValue",
        formatMoney(cost.optimized)
    );

    setText(
        "savingsMeterValue",
        formatMoney(cost.savings)
    );

    setText(
        "costMeterBadge",
        "Optimized"
    );

    setText(
        "savingsMeterBadge",
        `${cost.savings_percentage || 0}%`
    );

    const costFill =
        document.getElementById(
            "costMeterFill"
        );

    const savingsFill =
        document.getElementById(
            "savingsMeterFill"
        );

    const baseline =
        Number(cost.baseline || 0);

    const optimized =
        Number(cost.optimized || 0);

    const savings =
        Number(cost.savings || 0);

    if (costFill) {
        costFill.style.width =
            baseline > 0
                ? `${Math.min(
                    100,
                    (optimized / baseline) * 100
                )}%`
                : "0%";
    }

    if (savingsFill) {
        savingsFill.style.width =
            baseline > 0
                ? `${Math.min(
                    100,
                    (savings / baseline) * 100
                )}%`
                : "0%";
    }


    /* -----------------------------------------------------
       Response
       ----------------------------------------------------- */

    setText(
        "modelBadge",
        `${routing.ollama_model || routing.model || "--"} · Local Ollama`
    );

    setText(
        "responseText",
        data.response || ""
    );


    /* -----------------------------------------------------
       Show everything
       ----------------------------------------------------- */

    if (resultPanel) {
        resultPanel.classList.remove("hidden");
    }

    if (responsePanel) {
        responsePanel.classList.remove("hidden");
    }

    if (flowViz) {
        flowViz.classList.remove("hidden");
    }

    if (successMessage) {
        successMessage.classList.remove("hidden");
    }

    updateRoutingVisual(
        routing.selected_model
    );
}


/* =========================================================
   OPTIMIZE
   ========================================================= */

if (optimizeButton) {

    optimizeButton.addEventListener(
        "click",
        async () => {

            const prompt =
                promptInput
                    ? promptInput.value.trim()
                    : "";

            if (!prompt) {
                showError(
                    "Enter a prompt first."
                );
                return;
            }


            hideError();
            hideResults();
            startProcessing();
            setLoading(true);


            /*
             * Abort the browser request after 130 seconds.
             * This prevents the button from remaining stuck forever.
             */

            const controller =
                new AbortController();

            const timeoutId =
                setTimeout(
                    () => controller.abort(),
                    130000
                );


            try {

                const response =
                    await fetch(
                        "/api/optimize",
                        {
                            method: "POST",

                            credentials:
                                "same-origin",

                            headers: {
                                "Content-Type":
                                    "application/json",

                                "Accept":
                                    "application/json"
                            },

                            body: JSON.stringify({
                                prompt:
                                    prompt,

                                required_quality:
                                    Number(
                                        qualityInput
                                            ? qualityInput.value
                                            : 50
                                    )
                            }),

                            signal:
                                controller.signal
                        }
                    );


                /*
                 * Authentication failure
                 */

                if (
                    response.status ===
                    401
                ) {
                    throw new Error(
                        "Your login session has expired. Please log in again."
                    );
                }


                if (
                    response.status ===
                    403
                ) {
                    throw new Error(
                        "You do not have permission to use the optimizer."
                    );
                }


                /*
                 * Read JSON only when server
                 * actually returned JSON.
                 */

                const contentType =
                    response.headers.get(
                        "content-type"
                    ) || "";


                if (
                    !contentType.includes(
                        "application/json"
                    )
                ) {

                    const text =
                        await response.text();

                    throw new Error(
                        `Server returned HTTP ${response.status}.`
                        +
                        ` ${text.slice(0, 200)}`
                    );
                }


                const data =
                    await response.json();


                if (
                    !response.ok ||
                    data.success === false
                ) {
                    throw new Error(
                        data.error ||
                        "Optimization failed."
                    );
                }


                /*
                 * IMPORTANT:
                 * If we reach here the API has
                 * returned successfully.
                 */

                stopProcessing();

                renderResult(data);


            } catch (err) {

                stopProcessing();

                if (
                    err.name ===
                    "AbortError"
                ) {
                    showError(
                        "The request took too long. Ollama is still processing or the local server is busy."
                    );
                } else {
                    showError(
                        err.message ||
                        "Could not complete optimization."
                    );
                }

            } finally {

                clearTimeout(
                    timeoutId
                );

                setLoading(false);
            }
        }
    );
}


/* =========================================================
   COPY RESPONSE
   ========================================================= */

const copyResponse =
    document.getElementById(
        "copyResponse"
    );

if (copyResponse) {

    copyResponse.addEventListener(
        "click",
        async () => {

            const responseText =
                document.getElementById(
                    "responseText"
                );

            const text =
                responseText
                    ? responseText.textContent
                    : "";

            try {

                await navigator.clipboard.writeText(
                    text
                );

                copyResponse.innerHTML =
                    '<i class="bi bi-check2"></i>';

                setTimeout(
                    () => {
                        copyResponse.innerHTML =
                            '<i class="bi bi-copy"></i>';
                    },
                    1200
                );

            } catch (error) {

                console.error(
                    "Copy failed:",
                    error
                );
            }
        }
    );
}


/* =========================================================
   INITIALIZATION
   ========================================================= */

updatePromptCounter();

if (promptInput) {
    promptInput.addEventListener(
        "input",
        updatePromptCounter
    );
}

if (qualityInput && qualityValue) {
    qualityValue.textContent =
        qualityInput.value;
}

stopProcessing();