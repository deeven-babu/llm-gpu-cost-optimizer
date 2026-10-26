"""
ML-based prompt complexity classifier.

Replaces the heuristic complexity scoring with a real
trained text classifier while keeping inference fast
enough for a 16 GB RAM laptop (no GPU required):

    - TfidfVectorizer (word 1-2 grams, sublinear TF)
    - LogisticRegression (deterministic lbfgs solver,
      fixed random_state)

The classifier is trained lazily on first use from
utils.complexity_dataset.COMPLEXITY_DATASET and then
cached in-process. Training takes milliseconds for
this dataset size, so no model artifact needs to be
shipped or downloaded.

If scikit-learn is not installed the module degrades
gracefully: is_available() returns False and the
analyzer falls back to its previous heuristic.
"""

import threading


from .complexity_dataset import COMPLEXITY_DATASET


CLASSIFIER_ALGORITHM = (
    "TF-IDF (word 1-2 grams) + LogisticRegression"
)

RANDOM_STATE = 42


_labels = ("LOW", "MEDIUM", "HIGH")


_lock = threading.Lock()

_pipeline = None

_train_error = None


def is_available():
    """
    True when scikit-learn is importable and the
    classifier is trained (or can be trained).
    """
    try:

        import sklearn  # noqa: F401

        return True

    except ImportError:

        return False


def train_classifier():
    """
    Train the TF-IDF + LogisticRegression pipeline on the
    explicit dataset. Deterministic and reproducible:

        - static dataset (no sampling)
        - fixed random_state
        - deterministic lbfgs solver

    Returns the trained pipeline.
    """
    global _pipeline, _train_error

    with _lock:

        if _pipeline is not None:
            return _pipeline

        try:

            from sklearn.feature_extraction.text import (
                TfidfVectorizer,
            )

            from sklearn.linear_model import (
                LogisticRegression,
            )

            from sklearn.pipeline import Pipeline

            texts = [
                prompt
                for prompt, _ in COMPLEXITY_DATASET
            ]

            labels = [
                label
                for _, label in COMPLEXITY_DATASET
            ]

            _pipeline = Pipeline(
                [
                    (
                        "tfidf",
                        TfidfVectorizer(
                            lowercase=True,
                            ngram_range=(1, 2),
                            sublinear_tf=True,
                            min_df=1,
                            strip_accents="unicode",
                        ),
                    ),
                    (
                        "clf",
                        LogisticRegression(
                            max_iter=2000,
                            C=8.0,
                            random_state=RANDOM_STATE,
                        ),
                    ),
                ]
            )

            _pipeline.fit(texts, labels)

        except ImportError as error:

            # scikit-learn not installed: the analyzer
            # will fall back to the heuristic scorer.
            _pipeline = None
            _train_error = str(error)

            raise

    return _pipeline


def get_classifier():
    """
    Return the cached trained pipeline,
    training it on first use.
    """
    global _pipeline

    if _pipeline is None:
        train_classifier()

    return _pipeline


def classify_complexity(text):
    """
    Classify a prompt into LOW / MEDIUM / HIGH.

    Returns a dict:

        label        - "LOW" | "MEDIUM" | "HIGH"
        score        - int 0-100 continuous complexity
        confidence   - float 0-1 argmax probability
        probabilities- {"LOW": p, "MEDIUM": p, "HIGH": p}
        algorithm    - human readable algorithm name

    The score is produced from the class probabilities:

        score = 100 * (0.50 * P(MEDIUM) + 1.00 * P(HIGH))

    so a prompt that is certainly LOW scores near 0 and a
    prompt that is certainly HIGH scores near 100, with
    MEDIUM-prominent prompts landing mid-range.
    """
    pipeline = get_classifier()

    probabilities_raw = pipeline.predict_proba(
        [str(text or "")]
    )[0]

    probabilities = {
        label: float(probability)
        for label, probability in zip(
            pipeline.classes_,
            probabilities_raw,
        )
    }

    label = max(
        _labels,
        key=lambda name: probabilities[name],
    )

    score = round(
        100
        * (
            0.50 * probabilities["MEDIUM"]
            + 1.00 * probabilities["HIGH"]
        )
    )

    score = max(
        0,
        min(
            100,
            int(score),
        ),
    )

    return {
        "label": label,
        "score": score,
        "confidence": round(
            probabilities[label],
            4,
        ),
        "probabilities": {
            name: round(probability, 4)
            for name, probability in probabilities.items()
        },
        "algorithm": CLASSIFIER_ALGORITHM,
    }