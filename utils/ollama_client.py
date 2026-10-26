import os
import requests


OLLAMA_URL = "http://localhost:11434/api/generate"

OLLAMA_MODEL = "llama3.2:1b"

# Keep requests responsive during the hackathon.
# Can be overridden with LLMGPU_OLLAMA_TIMEOUT.
DEFAULT_TIMEOUT = 120

THINKING_MODEL_PREFIXES = (
    "deepseek-r1",
)

THINKING_ALLOWED_ENV = "LLMGPU_ALLOW_THINKING"


def _thinking_allowed():
    value = os.environ.get(
        THINKING_ALLOWED_ENV,
        "",
    ).strip().lower()

    return value not in (
        "",
        "0",
        "false",
        "no",
    )


def _resolve_timeout(timeout):
    if timeout is not None:
        return float(timeout)

    raw = os.environ.get(
        "LLMGPU_OLLAMA_TIMEOUT",
        str(DEFAULT_TIMEOUT),
    )

    try:
        return float(raw)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT


def generate_response(prompt, model=None, timeout=None):
    """
    Generate a response using the model selected by the router.

    The function fails clearly instead of leaving the browser
    waiting indefinitely.
    """

    selected_model = str(
        model or OLLAMA_MODEL
    ).strip()

    if not selected_model:
        raise RuntimeError(
            "No Ollama model was selected."
        )

    resolved_timeout = _resolve_timeout(timeout)

    payload = {
        "model": selected_model,
        "prompt": str(prompt),
        "stream": False,
    }

    # Disable DeepSeek-R1 thinking by default because it can be
    # extremely slow on CPU-only laptops.
    if (
        selected_model.lower().startswith(
            THINKING_MODEL_PREFIXES
        )
        and not _thinking_allowed()
    ):
        payload["think"] = False

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=resolved_timeout,
        )

        # Model does not exist locally.
        if response.status_code == 404:
            raise RuntimeError(
                f"Ollama model '{selected_model}' is not installed. "
                f"Run:\n\nollama pull {selected_model}"
            )

        # Some Ollama versions do not support `think`.
        if (
            response.status_code in (400, 422)
            and "think" in payload
        ):
            payload.pop("think")

            response = requests.post(
                OLLAMA_URL,
                json=payload,
                timeout=resolved_timeout,
            )

        response.raise_for_status()

    except requests.Timeout as error:
        raise RuntimeError(
            f"Ollama took longer than "
            f"{int(resolved_timeout)} seconds using "
            f"'{selected_model}'. "
            f"Try a simpler prompt or verify that the model "
            f"is running locally."
        ) from error

    except requests.ConnectionError as error:
        raise RuntimeError(
            "Ollama is not running. Start the Ollama application "
            "and try again."
        ) from error

    except requests.HTTPError as error:
        raise RuntimeError(
            f"Ollama returned HTTP {response.status_code} "
            f"for model '{selected_model}'."
        ) from error

    except requests.RequestException as error:
        raise RuntimeError(
            f"Could not connect to Ollama: {error}"
        ) from error

    try:
        data = response.json()

    except ValueError as error:
        raise RuntimeError(
            "Ollama returned invalid JSON."
        ) from error

    generated = (
        data.get("response")
        if isinstance(data, dict)
        else None
    )

    if not isinstance(generated, str):
        raise RuntimeError(
            f"Ollama model '{selected_model}' returned "
            "an invalid response."
        )

    generated = generated.strip()

    # Remove any remaining <think>...</think> wrapper.
    if "<think>" in generated.lower():
        lowered = generated.lower()
        end = lowered.find("</think>")

        if end != -1:
            generated = generated[
                end + len("</think>"):
            ].strip()

    if not generated:
        raise RuntimeError(
            f"Ollama model '{selected_model}' returned "
            "an empty response."
        )

    return generated