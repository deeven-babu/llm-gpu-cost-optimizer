import sqlite3

import pytest

import utils.cache as cache
import utils.database as database


@pytest.fixture()
def cache_db():

    database.initialize_database()

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )
    connection.execute("DELETE FROM prompt_cache")
    connection.execute("DELETE FROM request_history")
    connection.commit()
    connection.close()

    yield

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )
    connection.execute("DELETE FROM prompt_cache")
    connection.execute("DELETE FROM request_history")
    connection.commit()
    connection.close()


def _save_at(prompt, response, model, tokens, cost, created_at, monkeypatch):
    """
    Save a cache entry at a fixed, deterministic timestamp
    without waiting in real time.
    """
    with monkeypatch.context() as context:
        context.setattr(
            cache,
            "_utc_now",
            lambda: created_at,
        )
        cache.save_cached_response(
            prompt,
            response,
            model,
            tokens,
            cost,
        )


# =============================================================
# NORMALIZATION
# =============================================================

def test_normalize_prompt_handles_case_and_whitespace():

    assert (
        cache.normalize_prompt(
            "  Hello   World  "
        )
        == "hello world"
    )

    assert (
        cache.normalize_prompt(
            "EXPLAIN\n\tTHIS   THING"
        )
        == "explain this thing"
    )


def test_normalize_prompt_preserves_meaningful_punctuation():

    assert (
        cache.normalize_prompt(
            "Why,  really?  "
        )
        == "why, really?"
    )


# =============================================================
# NORMALIZED EXACT MATCH
# =============================================================

def test_normalized_equivalent_prompts_hit(
    cache_db,
):

    cache.save_cached_response(
        "Explain Why This API Is A Tradeoff",
        "cached response",
        "small",
        50,
        0.001,
    )

    result = cache.get_cached_response(
        "  explain why this   api is a tradeoff  "
    )

    assert result is not None

    assert result["response"] == "cached response"

    assert result["source"] == "exact"

    assert result["similarity_score"] == 1.0


# =============================================================
# SIMILARITY LOOKUP
# =============================================================

def test_similar_prompt_hits_above_threshold(
    cache_db,
):

    cached_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights"
    )

    similar_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights please"
    )

    cache.save_cached_response(
        cached_prompt,
        "summary",
        "medium",
        60,
        0.002,
    )

    result = cache.get_cached_response(
        similar_prompt
    )

    assert result is not None

    assert result["source"] == "similar"

    assert result["similarity_score"] >= 0.90

    assert result["response"] == "summary"


def test_dissimilar_prompt_misses(
    cache_db,
):

    cache.save_cached_response(
        "Summarize the quarterly report and include "
        "the key financial highlights",
        "summary",
        "medium",
        60,
        0.002,
    )

    result = cache.get_cached_response(
        "Write a Python function to sort a list"
    )

    assert result is None


# =============================================================
# TTL / EXPIRATION
# =============================================================

def test_expired_entry_behaves_as_miss(
    cache_db,
    monkeypatch,
):

    _save_at(
        "Cache me please",
        "old response",
        "small",
        10,
        0.0001,
        "2020-01-01 00:00:00",
        monkeypatch,
    )

    result = cache.get_cached_response(
        "Cache me please"
    )

    assert result is None


def test_expired_entries_are_purged(
    cache_db,
    monkeypatch,
):

    _save_at(
        "Fresh prompt here",
        "old response",
        "small",
        10,
        0.0001,
        "2020-01-01 00:00:00",
        monkeypatch,
    )

    purged = cache.purge_expired()

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )

    count = connection.execute(
        "SELECT COUNT(*) FROM prompt_cache"
    ).fetchone()[0]

    connection.close()

    assert purged >= 1

    assert count == 0


def test_save_preserves_hit_count_and_last_accessed(
    cache_db,
):

    cache.save_cached_response(
        "Persist my stats",
        "first response",
        "small",
        10,
        0.0001,
    )

    cache.get_cached_response(
        "Persist my stats"
    )

    cache.save_cached_response(
        "Persist my stats",
        "replaced response",
        "small",
        10,
        0.0001,
    )

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )
    connection.row_factory = sqlite3.Row

    row = connection.execute(
        "SELECT response, hit_count, "
        "last_accessed FROM prompt_cache "
        "WHERE prompt_hash = ?",
        (cache.cache_key("Persist my stats"),),
    ).fetchone()

    connection.close()

    assert row["response"] == "replaced response"

    assert row["hit_count"] == 1

    assert row["last_accessed"] is not None


# =============================================================
# STATISTICS
# =============================================================

def test_hit_count_increments(
    cache_db,
):

    cache.save_cached_response(
        "Count my hits",
        "response",
        "small",
        10,
        0.0001,
    )

    cache.get_cached_response(
        "Count my hits"
    )

    cache.get_cached_response(
        "Count my hits"
    )

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )
    connection.row_factory = sqlite3.Row

    row = connection.execute(
        "SELECT hit_count FROM prompt_cache "
        "WHERE prompt_hash = ?",
        (cache.cache_key("Count my hits"),),
    ).fetchone()

    connection.close()

    assert row is not None

    assert row["hit_count"] == 2


def test_last_accessed_updates(
    cache_db,
):

    cache.save_cached_response(
        "Track my access",
        "response",
        "small",
        10,
        0.0001,
    )

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )
    connection.row_factory = sqlite3.Row

    before = connection.execute(
        "SELECT last_accessed FROM prompt_cache "
        "WHERE prompt_hash = ?",
        (cache.cache_key("Track my access"),),
    ).fetchone()

    connection.close()

    assert before["last_accessed"] is None

    cache.get_cached_response(
        "Track my access"
    )

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )
    connection.row_factory = sqlite3.Row

    after = connection.execute(
        "SELECT last_accessed FROM prompt_cache "
        "WHERE prompt_hash = ?",
        (cache.cache_key("Track my access"),),
    ).fetchone()

    connection.close()

    assert after["last_accessed"] is not None


def test_cache_source_is_recorded(
    cache_db,
):

    cached_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights"
    )

    similar_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights please"
    )

    cache.save_cached_response(
        cached_prompt,
        "summary",
        "medium",
        60,
        0.002,
    )

    result = cache.get_cached_response(
        similar_prompt
    )

    assert result["source"] == "similar"

    connection = sqlite3.connect(
        cache.DATABASE_PATH
    )
    connection.row_factory = sqlite3.Row

    row = connection.execute(
        "SELECT source FROM prompt_cache "
        "WHERE prompt_hash = ?",
        (cache.cache_key(cached_prompt),),
    ).fetchone()

    connection.close()

    assert row["source"] == "similar"


def test_cache_statistics(
    cache_db,
):

    cache.save_cached_response(
        "Hello world",
        "hi",
        "small",
        5,
        0.0001,
    )

    cache.get_cached_response(
        "Hello world"
    )

    stats = cache.get_cache_statistics()

    assert stats["cache_entries"] == 1

    assert stats["cache_total_hits"] == 1

    assert stats["cache_exact_entries"] == 1

    assert stats["cache_similar_entries"] == 0


# =============================================================
# CAPABILITY GUARD
# =============================================================

def test_similarity_hit_capability_guard(
    cache_db,
):

    cached_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights"
    )

    similar_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights please"
    )

    cache.save_cached_response(
        cached_prompt,
        "summary",
        "small",
        60,
        0.002,
    )

    blocked = cache.get_cached_response(
        similar_prompt,
        required_capability=50,
    )

    assert blocked is None

    allowed = cache.get_cached_response(
        similar_prompt,
        required_capability=30,
    )

    assert allowed is not None

    assert allowed["source"] == "similar"


# =============================================================
# CLEAR
# =============================================================

def test_clear_cache(
    cache_db,
):

    cache.save_cached_response(
        "Hello world",
        "hi",
        "small",
        5,
        0.0001,
    )

    cache.clear_cache()

    stats = cache.get_cache_statistics()

    assert stats["cache_entries"] == 0

    assert (
        cache.get_cached_response(
            "Hello world"
        )
        is None
    )