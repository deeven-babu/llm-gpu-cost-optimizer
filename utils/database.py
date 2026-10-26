import os
import sqlite3
from datetime import datetime, timezone


DATABASE_PATH = os.path.join(
    os.path.dirname(
        os.path.dirname(__file__)
    ),
    "instance",
    "optimizer.db",
)


def _connect():
    os.makedirs(
        os.path.dirname(
            DATABASE_PATH
        ),
        exist_ok=True,
    )

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.row_factory = sqlite3.Row

    return connection


def utc_timestamp():
    """
    Current UTC time formatted exactly like SQLite CURRENT_TIMESTAMP
    (``YYYY-MM-DD HH:MM:SS``) so analytics-session timestamps compare
    correctly against ``created_at`` values in request_history.
    """
    return datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def _add_missing_columns(
    connection
):
    """
    Add Phase 4 columns to an existing
    Phase 1–3 database.
    """

    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(request_history)"
        ).fetchall()
    }

    additions = {
        "input_tokens":
            "INTEGER NOT NULL DEFAULT 0",

        "output_tokens":
            "INTEGER NOT NULL DEFAULT 0",

        "token_cost":
            "REAL NOT NULL DEFAULT 0",

        "gpu_cost":
            "REAL NOT NULL DEFAULT 0",

        "infrastructure_cost":
            "REAL NOT NULL DEFAULT 0",

        "runtime_seconds":
            "REAL NOT NULL DEFAULT 0",

        # Real Ollama model identity ("llama3.2:1b", ...)
        # and routing tier ("CHEAP"/"MEDIUM"/"EXPENSIVE").
        # Nullable so existing rows keep their meaning.
        "ollama_model":
            "TEXT",

        "selected_tier":
            "TEXT",

        # Authenticated user attribution ("manager",
        # "employee", ...). Nullable for legacy rows.
        "username":
            "TEXT",
    }

    for name, definition in additions.items():

        if name not in columns:

            connection.execute(
                f"""
                ALTER TABLE request_history
                ADD COLUMN {name}
                {definition}
                """
            )

    connection.commit()


def _add_missing_cache_columns(
    connection
):
    """
    Add Phase 5 columns to an existing
    prompt_cache table.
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

    connection.commit()


def initialize_database():
    connection = _connect()

    try:

        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS request_history (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                prompt TEXT NOT NULL,

                response TEXT,

                task_type TEXT NOT NULL,

                token_estimate INTEGER NOT NULL,

                input_tokens INTEGER NOT NULL DEFAULT 0,

                output_tokens INTEGER NOT NULL DEFAULT 0,

                complexity INTEGER NOT NULL,

                required_quality INTEGER NOT NULL,

                selected_model TEXT NOT NULL,

                cache_hit INTEGER NOT NULL,

                optimized_cost REAL NOT NULL,

                baseline_cost REAL NOT NULL,

                savings REAL NOT NULL,

                token_cost REAL NOT NULL DEFAULT 0,

                gpu_cost REAL NOT NULL DEFAULT 0,

                infrastructure_cost REAL NOT NULL DEFAULT 0,

                runtime_seconds REAL NOT NULL DEFAULT 0,

                ollama_model TEXT,

                selected_tier TEXT,

                username TEXT,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );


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
            );
            """
        )

        _add_missing_columns(
            connection
        )

        _add_missing_cache_columns(
            connection
        )

        # -----------------------------------------------------
        # Legacy database migration
        # -----------------------------------------------------

        legacy_requests = connection.execute(
            """
            SELECT 1
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'requests'
            """
        ).fetchone()

        history_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM request_history
            """
        ).fetchone()[0]

        if (
            legacy_requests
            and history_count == 0
        ):

            connection.execute(
                """
                INSERT INTO request_history
                (
                    prompt,
                    response,
                    task_type,
                    token_estimate,
                    complexity,
                    required_quality,
                    selected_model,
                    cache_hit,
                    optimized_cost,
                    baseline_cost,
                    savings,
                    created_at
                )

                SELECT
                    prompt,
                    response,
                    COALESCE(
                        task_type,
                        'simple'
                    ),
                    estimated_tokens,
                    COALESCE(
                        complexity_score,
                        1
                    ),
                    required_quality,
                    lower(model),
                    COALESCE(
                        cache_hit,
                        0
                    ),
                    COALESCE(
                        optimized_cost,
                        0
                    ),
                    COALESCE(
                        baseline_cost,
                        0
                    ),
                    COALESCE(
                        savings,
                        0
                    ),
                    created_at

                FROM requests
                """
            )

            connection.commit()

        legacy_cache = connection.execute(
            """
            SELECT 1
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'cache'
            """
        ).fetchone()

        prompt_cache_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM prompt_cache
            """
        ).fetchone()[0]

        if (
            legacy_cache
            and prompt_cache_count == 0
        ):

            connection.execute(
                """
                INSERT OR IGNORE INTO prompt_cache
                (
                    prompt_hash,
                    prompt,
                    response,
                    model,
                    tokens,
                    cost,
                    created_at
                )

                SELECT
                    prompt_hash,
                    prompt,
                    response,
                    lower(model),
                    token_count,
                    estimated_cost,
                    created_at

                FROM cache
                """
            )

            connection.commit()

    finally:

        connection.close()


def save_request(
    prompt,
    task_type,
    token_estimate,
    complexity,
    required_quality,
    selected_model,
    cache_hit,
    optimized_cost,
    baseline_cost,
    savings,
    response="",
    input_tokens=0,
    output_tokens=0,
    cost_breakdown=None,
    ollama_model=None,
    selected_tier=None,
    username=None,
):
    connection = _connect()

    try:

        initialize_database()

        breakdown = (
            cost_breakdown
            or {}
        )

        cursor = connection.execute(
            """
            INSERT INTO request_history
            (
                prompt,
                response,
                task_type,
                token_estimate,
                input_tokens,
                output_tokens,
                complexity,
                required_quality,
                selected_model,
                cache_hit,
                optimized_cost,
                baseline_cost,
                savings,
                token_cost,
                gpu_cost,
                infrastructure_cost,
                runtime_seconds,
                ollama_model,
                selected_tier,
                username
            )

            VALUES
            (
                ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?
            )
            """,
            (
                prompt,
                response,
                task_type,
                int(token_estimate),
                int(input_tokens),
                int(output_tokens),
                int(complexity),
                int(required_quality),
                selected_model,
                int(bool(cache_hit)),
                float(optimized_cost),
                float(baseline_cost),
                float(savings),
                float(
                    breakdown.get(
                        "token_cost",
                        0,
                    )
                ),
                float(
                    breakdown.get(
                        "gpu_cost",
                        0,
                    )
                ),
                float(
                    breakdown.get(
                        "infrastructure_cost",
                        0,
                    )
                ),
                float(
                    breakdown.get(
                        "runtime_seconds",
                        0,
                    )
                ),
                ollama_model,
                selected_tier,
                username,
            ),
        )

        connection.commit()

        return cursor.lastrowid

    finally:

        connection.close()


def _resolve_role(username):
    """
    Resolve a role from a username using the demo user
    registry. Returns "Legacy" for unknown / missing
    usernames so legacy records render gracefully.
    """
    from utils.auth import DEMO_USERS

    if not username:
        return "Legacy"

    record = DEMO_USERS.get(
        str(username).strip().lower()
    )

    return (
        record["role"]
        if record is not None
        else "Legacy"
    )


def _enrich_row(row):
    """
    Normalize a request_history row for API/UI consumption.

    - Missing username -> "Unknown / Legacy"
    - Adds a "role" field derived from the username
    """
    username = row.get("username")

    if not username:
        row["username"] = "Unknown / Legacy"

    row["role"] = _resolve_role(username)

    return row


def get_recent_requests(
    limit=50,
    since=None,
):
    """
    Return recent requests with user attribution.

    The role column is resolved from the authenticated user
    records. Legacy rows without a username are labeled
    "Unknown / Legacy" with role "Legacy".

    ``since`` optionally restricts results to rows created at or
    after the given UTC timestamp (analytics session window).
    Rows are only filtered — never modified or deleted.
    """
    connection = _connect()

    try:

        initialize_database()

        session_filter = (
            "WHERE created_at >= ? "
            if since
            else ""
        )

        params = []

        if since:
            params.append(since)

        params.append(
            max(
                1,
                int(limit),
            )
        )

        rows = connection.execute(
            f"""
            SELECT *
            FROM request_history
            {session_filter}
            ORDER BY id DESC
            LIMIT ?
            """,
            tuple(params),
        ).fetchall()

        return [
            _enrich_row(dict(row))
            for row in rows
        ]

    finally:

        connection.close()


def get_dashboard_statistics(
    since=None,
):
    """
    Aggregate Manager Overview metrics from request_history.

    ``since`` optionally restricts every metric (totals, averages,
    model distribution, per-user grouping) to requests created at or
    after the given UTC timestamp — the analytics-session window.
    Existing rows are only filtered, never modified or deleted.
    """
    connection = _connect()

    try:

        initialize_database()

        session_filter = (
            "WHERE created_at >= ?"
            if since
            else ""
        )

        row = connection.execute(
            f"""
            SELECT

                COUNT(*)
                    total_requests,

                COALESCE(
                    SUM(cache_hit),
                    0
                )
                    cache_hits,

                COALESCE(
                    SUM(optimized_cost),
                    0
                )
                    total_optimized_cost,

                COALESCE(
                    SUM(baseline_cost),
                    0
                )
                    total_baseline_cost,

                COALESCE(
                    SUM(savings),
                    0
                )
                    total_savings,

                COALESCE(
                    SUM(token_cost),
                    0
                )
                    total_token_cost,

                COALESCE(
                    SUM(gpu_cost),
                    0
                )
                    total_gpu_cost,

                COALESCE(
                    SUM(infrastructure_cost),
                    0
                )
                    total_infrastructure_cost,

                COALESCE(
                    SUM(runtime_seconds),
                    0
                )
                    total_runtime_seconds,

                COALESCE(
                    SUM(input_tokens),
                    0
                )
                    total_input_tokens,

                COALESCE(
                    SUM(output_tokens),
                    0
                )
                    total_output_tokens,

                COALESCE(
                    AVG(complexity),
                    0
                )
                    avg_complexity,

                COALESCE(
                    AVG(required_quality),
                    0
                )
                    avg_required_capability

            FROM request_history
            {session_filter}
            """,
            (since,) if since else (),
        ).fetchone()

        total = row[
            "total_requests"
        ]

        baseline = row[
            "total_baseline_cost"
        ]

        optimized = row[
            "total_optimized_cost"
        ]

        savings = row[
            "total_savings"
        ]

        usage = {
            f"{name}_count":
                connection.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM request_history
                    WHERE selected_model = ?
                    {"AND created_at >= ?" if since else ""}
                    """,
                    ((name,) + ((since,) if since else ())),
                ).fetchone()[0]

            for name in (
                "small",
                "medium",
                "large",
            )
        }

        raw_by_user = connection.execute(
            f"""
            SELECT

                COALESCE(
                    username,
                    'Unknown / Legacy'
                )
                    AS username,

                COUNT(*) AS request_count,

                COALESCE(
                    SUM(optimized_cost),
                    0
                )
                    AS total_cost,

                COALESCE(
                    SUM(savings),
                    0
                )
                    AS total_savings,

                COALESCE(
                    AVG(complexity),
                    0
                )
                    AS avg_complexity

            FROM request_history
            {session_filter}
            GROUP BY COALESCE(
                username,
                'Unknown / Legacy'
            )
            ORDER BY request_count DESC,
                     username ASC
            """,
            (since,) if since else (),
        ).fetchall()

        requests_by_user = [
            _enrich_row(dict(user_row))
            for user_row in raw_by_user
        ]

        return {
            "total_requests": total,

            "cache_hits":
                row["cache_hits"],

            "cache_misses":
                total
                - row["cache_hits"],

            "cache_hit_rate":
                round(
                    row["cache_hits"]
                    / total
                    * 100,
                    2,
                )
                if total
                else 0.0,

            "total_optimized_cost":
                round(
                    row[
                        "total_optimized_cost"
                    ],
                    6,
                ),

            "total_baseline_cost":
                round(
                    baseline,
                    6,
                ),

            "total_savings":
                round(
                    row[
                        "total_savings"
                    ],
                    6,
                ),

            "savings_percentage":
                round(
                    row[
                        "total_savings"
                    ]
                    / baseline
                    * 100,
                    2,
                )
                if baseline
                else 0.0,

            "total_token_cost":
                round(
                    row[
                        "total_token_cost"
                    ],
                    6,
                ),

            "total_gpu_cost":
                round(
                    row[
                        "total_gpu_cost"
                    ],
                    6,
                ),

            "total_infrastructure_cost":
                round(
                    row[
                        "total_infrastructure_cost"
                    ],
                    6,
                ),

            "total_runtime_seconds":
                round(
                    row[
                        "total_runtime_seconds"
                    ],
                    6,
                ),

            "total_input_tokens":
                row[
                    "total_input_tokens"
                ],

            "total_output_tokens":
                row[
                    "total_output_tokens"
                ],

            "model_distribution":
                usage,

            "requests_by_user":
                requests_by_user,

            "average_cost_per_request":
                round(
                    optimized / total,
                    6,
                )
                if total
                else 0.0,

            "average_savings_per_request":
                round(
                    savings / total,
                    6,
                )
                if total
                else 0.0,

            "average_complexity":
                round(
                    row["avg_complexity"],
                    2,
                ),

            "average_required_capability":
                round(
                    row["avg_required_capability"],
                    2,
                ),
        }

    finally:

        connection.close()