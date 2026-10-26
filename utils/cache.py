import hashlib
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

from .models import get_model, resolve_model_capability


DATABASE_PATH = os.path.join(
    os.path.dirname(
        os.path.dirname(__file__)
    ),
    "instance",
    "optimizer.db",
)


# ---------------------------------------------------------
# Cache tuning knobs
# ---------------------------------------------------------

#: Seconds a cached entry stays valid before it expires.
CACHE_TTL_SECONDS = int(
    os.environ.get(
        "CACHE_TTL_SECONDS",
        "3600",
    )
)

#: Minimum SequenceMatcher ratio (0.0–1.0) that counts as a
#: similarity-based cache hit.
CACHE_SIMILARITY_THRESHOLD = 0.90

#: Maximum number of recent entries scanned for a similar match.
CACHE_SIMILARITY_CANDIDATES = 100


# ---------------------------------------------------------
# Prompt normalization
# ---------------------------------------------------------

def normalize_prompt(prompt):
    """
    Normalize a prompt for consistent cache lookup.

    - trims leading/trailing whitespace
    - collapses repeated whitespace into a single space
    - lowercases the prompt

    Punctuation is intentionally preserved so meaningfully
    different prompts are not merged.
    """
    text = str(prompt or "")
    return " ".join(
        text.split()
    ).strip().lower()


def prompt_hash(prompt):
    """SHA-256 hex digest of the given text."""
    return hashlib.sha256(
        str(prompt).encode("utf-8")
    ).hexdigest()


def cache_key(prompt):
    """Cache lookup key: hash of the normalized prompt."""
    return prompt_hash(
        normalize_prompt(prompt)
    )


def _utc_now():
    """
    Return the current UTC timestamp in SQLite's
    native text format (YYYY-MM-DD HH:MM:SS).

    Centralizing time generation makes TTL behavior
    deterministic and testable without sleeping.
    """
    return datetime.now(
        timezone.utc
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


# ---------------------------------------------------------
# Connection / schema
# ---------------------------------------------------------

def _connect():
    os.makedirs(
        os.path.dirname(DATABASE_PATH),
        exist_ok=True,
    )
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def _migrate_prompt_cache(connection):
    """
    Add Phase 5 columns to an existing prompt_cache table.
    """
    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(prompt_cache)"
        ).fetchall()
    }

    additions = {
        "hit_count":
            "INTEGER NOT NULL DEFAULT 0",

        "last_accessed":
            "TEXT",

        "source":
            "TEXT NOT NULL DEFAULT 'exact'",
    }

    for name, definition in additions.items():

        if name not in columns:

            connection.execute(
                f"""
                ALTER TABLE prompt_cache
                ADD COLUMN {name}
                {definition}
                """
            )


def _ensure_table(connection):
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS prompt_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prompt_hash TEXT UNIQUE NOT NULL,
            prompt TEXT NOT NULL,
            response TEXT NOT NULL,
            model TEXT NOT NULL,
            tokens INTEGER NOT NULL,
            cost REAL NOT NULL,
            hit_count INTEGER NOT NULL DEFAULT 0,
            last_accessed TEXT,
            source TEXT NOT NULL DEFAULT 'exact',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    _migrate_prompt_cache(connection)
    connection.commit()


def _purge_expired(connection):
    """
    Delete expired cache entries and return how many were removed.

    The TTL cutoff is computed in Python from the timestamp
    helper so tests can control time deterministically.
    """
    seconds = int(CACHE_TTL_SECONDS)

    if seconds <= 0:
        return 0

    now = datetime.strptime(
        _utc_now(),
        "%Y-%m-%d %H:%M:%S",
    )

    cutoff = (
        now
        - timedelta(
            seconds=seconds
        )
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor = connection.execute(
        """
        DELETE FROM prompt_cache
        WHERE created_at <= ?
        """,
        (cutoff,),
    )

    connection.commit()
    return max(0, cursor.rowcount)


# ---------------------------------------------------------
# Row helpers
# ---------------------------------------------------------

def _row_to_dict(row):
    return {
        "id": row["id"],
        "prompt_hash": row["prompt_hash"],
        "prompt": row["prompt"],
        "response": row["response"],
        "model": row["model"],
        "tokens": row["tokens"],
        "cost": row["cost"],
        "hit_count": row["hit_count"],
        "last_accessed": row["last_accessed"],
        "source": row["source"],
        "created_at": row["created_at"],
    }


def _record_access(connection, cache_id, source):
    connection.execute(
        """
        UPDATE prompt_cache
        SET hit_count = hit_count + 1,
            last_accessed = ?,
            source = ?
        WHERE id = ?
        """,
        (
            _utc_now(),
            source,
            cache_id,
        ),
    )
    connection.commit()


def _candidate_capability(model):
    """
    Resolve the capability of a cached model reference.

    Accepts both legacy tier names ("small") and real
    Ollama model names ("llama3.2:1b") so the similarity
    capability guard keeps working for entries saved
    after the switch to real Ollama models.
    """
    try:
        return float(
            get_model(model)["capability"]
        )
    except (
        ValueError,
        TypeError,
    ):
        pass

    capability = resolve_model_capability(
        model
    )

    if capability is None:
        return 0.0

    return float(capability)


# ---------------------------------------------------------
# Similarity lookup
# ---------------------------------------------------------

def _find_similar_match(
    connection,
    normalized_prompt,
    required_capability=None,
):
    """
    Scan the bounded, most-recently-used cache for the best
    similar prompt above the similarity threshold.

    A candidate whose model capability is lower than the
    required capability is never served.
    """
    candidates = connection.execute(
        """
        SELECT *
        FROM prompt_cache
        ORDER BY COALESCE(
            last_accessed,
            created_at
        ) DESC
        LIMIT ?
        """,
        (CACHE_SIMILARITY_CANDIDATES,),
    ).fetchall()

    if not candidates:
        return None, 0.0

    best = None
    best_score = 0.0

    for candidate in candidates:

        candidate_text = normalize_prompt(
            candidate["prompt"]
        )

        score = SequenceMatcher(
            None,
            normalized_prompt,
            candidate_text,
        ).ratio()

        if score < CACHE_SIMILARITY_THRESHOLD:
            continue

        if required_capability is not None:

            if (
                _candidate_capability(
                    candidate["model"]
                )
                < required_capability
            ):
                continue

        if score > best_score:
            best = candidate
            best_score = score

    return best, best_score


# ---------------------------------------------------------
# Public cache API
# ---------------------------------------------------------

def get_cached_response(
    prompt,
    required_capability=None,
):
    """
    Look up a cached response.

    Returns None on a miss.

    On a hit returns the cached row plus:
        source           - "exact" or "similar"
        similarity_score - 1.0 for exact, ratio for similar

    Expired entries are purged before lookup.
    """
    connection = _connect()

    try:

        _ensure_table(connection)
        _purge_expired(connection)

        normalized = normalize_prompt(prompt)

        row = connection.execute(
            "SELECT * FROM prompt_cache "
            "WHERE prompt_hash = ?",
            (cache_key(prompt),),
        ).fetchone()

        if row is not None:

            details = _row_to_dict(row)
            details["source"] = "exact"
            details["similarity_score"] = 1.0

            _record_access(
                connection,
                row["id"],
                "exact",
            )

            return details

        row, score = _find_similar_match(
            connection,
            normalized,
            required_capability,
        )

        if row is not None:

            details = _row_to_dict(row)
            details["source"] = "similar"
            details["similarity_score"] = round(
                score,
                4,
            )

            _record_access(
                connection,
                row["id"],
                "similar",
            )

            return details

        return None

    finally:

        connection.close()


def save_cached_response(
    prompt,
    response,
    model,
    tokens,
    cost,
):
    """
    Store a generated response in the prompt cache.

    The cache key is the SHA-256 hash of the normalized
    prompt; the original prompt is preserved as-is.

    Existing entries are updated in place with an UPSERT
    (ON CONFLICT) so hit_count, last_accessed, and source
    history are never destroyed by a re-save.
    """
    connection = _connect()

    try:

        _ensure_table(connection)
        _purge_expired(connection)

        connection.execute(
            """
            INSERT INTO prompt_cache
            (
                prompt_hash,
                prompt,
                response,
                model,
                tokens,
                cost,
                hit_count,
                source,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 0, 'exact', ?)
            ON CONFLICT(prompt_hash) DO UPDATE SET
                prompt = excluded.prompt,
                response = excluded.response,
                model = excluded.model,
                tokens = excluded.tokens,
                cost = excluded.cost,
                created_at = excluded.created_at
            """,
            (
                cache_key(prompt),
                str(prompt),
                response,
                model,
                int(tokens),
                float(cost),
                _utc_now(),
            ),
        )

        connection.commit()

    finally:

        connection.close()


def purge_expired():
    """Delete expired cache entries; returns the number purged."""
    connection = _connect()

    try:

        _ensure_table(connection)
        return _purge_expired(connection)

    finally:

        connection.close()


def get_cache_statistics():
    """
    Return cache-level statistics for the dashboard.
    """
    connection = _connect()

    try:

        _ensure_table(connection)
        _purge_expired(connection)

        total = connection.execute(
            "SELECT COUNT(*) FROM prompt_cache"
        ).fetchone()[0]

        total_hits = connection.execute(
            """
            SELECT COALESCE(SUM(hit_count), 0)
            FROM prompt_cache
            """
        ).fetchone()[0]

        exact_entries = connection.execute(
            "SELECT COUNT(*) FROM prompt_cache "
            "WHERE source = 'exact'"
        ).fetchone()[0]

        similar_entries = connection.execute(
            "SELECT COUNT(*) FROM prompt_cache "
            "WHERE source = 'similar'"
        ).fetchone()[0]

        return {
            "cache_entries": total,
            "cache_total_hits": total_hits,
            "cache_exact_entries": exact_entries,
            "cache_similar_entries": similar_entries,
        }

    finally:

        connection.close()


def clear_cache():
    connection = _connect()

    try:

        _ensure_table(connection)
        connection.execute("DELETE FROM prompt_cache")
        connection.commit()

    finally:

        connection.close()
