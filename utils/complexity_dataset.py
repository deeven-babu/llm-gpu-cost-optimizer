"""
Explicit training dataset for prompt complexity classification.

Categories covered (per hackathon requirements):

    LOW     - simple factual questions
            - simple transformations
            - short summarization / creative one-liners

    MEDIUM  - summarization of real content
            - normal coding
            - moderate reasoning

    HIGH    - multi-step reasoning
            - architecture / design
            - difficult coding / debugging
            - complex analytical prompts

Labels are balanced enough for a small TF-IDF +
LogisticRegression text classifier. Inference is
deterministic: the classifier uses a fixed
random_state and the dataset is static.
"""

COMPLEXITY_DATASET = [
    # -----------------------------------------------------
    # LOW - simple factual questions
    # -----------------------------------------------------
    ("What is the capital of France?", "LOW"),
    ("Who wrote Romeo and Juliet?", "LOW"),
    ("How many days are in a leap year?", "LOW"),
    ("What does HTTP stand for?", "LOW"),
    ("Define inflation in one sentence.", "LOW"),
    ("What is the boiling point of water?", "LOW"),
    ("Name the largest planet in the solar system.", "LOW"),
    ("What year did the Berlin Wall fall?", "LOW"),
    ("Is Python interpreted or compiled?", "LOW"),
    ("What is 15 percent of 200?", "LOW"),

    # -----------------------------------------------------
    # LOW - simple transformations
    # -----------------------------------------------------
    ("Convert this sentence to passive voice: The dog chased the ball.", "LOW"),
    ("Rewrite 'I need help' more politely.", "LOW"),
    ("Translate 'good morning' into Spanish.", "LOW"),
    ("Change these dates from US to European format.", "LOW"),
    ("Fix the typo in this sentence.", "LOW"),
    ("Turn this list into a comma separated string.", "LOW"),
    ("Uppercase every word in this title.", "LOW"),
    ("Replace all semicolons with commas in this text.", "LOW"),

    # -----------------------------------------------------
    # LOW - short summaries and one-liners
    # -----------------------------------------------------
    ("Hello", "LOW"),
    ("Hi there, how are you?", "LOW"),
    ("Summarize this paragraph in one short sentence.", "LOW"),
    ("Give me a one line summary of this note.", "LOW"),
    ("Write a short haiku about rain.", "LOW"),
    ("Suggest a name for my coffee shop.", "LOW"),
    ("What should I call my new blog?", "LOW"),
    ("Tell me a fun fact about octopuses.", "LOW"),

    # -----------------------------------------------------
    # MEDIUM - summarization of real content
    # -----------------------------------------------------
    ("Summarize this report into five bullet points for the leadership team.", "MEDIUM"),
    ("Summarize the key findings of this article in a paragraph.", "MEDIUM"),
    ("Condense this meeting transcript into action items and owners.", "MEDIUM"),
    ("Give me a TLDR of this whitepaper with the main recommendations.", "MEDIUM"),
    ("Write an executive summary of the attached project update.", "MEDIUM"),
    ("Summarize the quarterly report and include the key financial highlights.", "MEDIUM"),

    # -----------------------------------------------------
    # MEDIUM - normal coding
    # -----------------------------------------------------
    ("Write a Python function that reverses a string.", "MEDIUM"),
    ("Write a SQL query to find duplicate emails in a users table.", "MEDIUM"),
    ("Create a REST API endpoint that returns a list of products in Flask.", "MEDIUM"),
    ("Write a JavaScript function to validate an email address.", "MEDIUM"),
    ("Write a bash script that backs up a folder every night.", "MEDIUM"),
    ("Refactor this function to use list comprehensions.", "MEDIUM"),
    ("Show me how to read a CSV file with pandas and plot a column.", "MEDIUM"),
    ("Write unit tests for this helper function.", "MEDIUM"),

    # -----------------------------------------------------
    # MEDIUM - moderate reasoning
    # -----------------------------------------------------
    ("Why should we compare these designs step by step?", "MEDIUM"),
    ("Explain the tradeoffs between monoliths and microservices.", "MEDIUM"),
    ("Compare remote work and office work for a small team.", "MEDIUM"),
    ("Analyze why this marketing campaign underperformed last quarter.", "MEDIUM"),
    ("Explain the difference between TCP and UDP and when to use each.", "MEDIUM"),
    ("What are the pros and cons of buying versus renting equipment?", "MEDIUM"),
    ("Evaluate whether our team should adopt a four day work week.", "MEDIUM"),
    ("Explain how compound interest works with a simple example.", "MEDIUM"),
    ("Why does this algorithm run faster on sorted data?", "MEDIUM"),

    # -----------------------------------------------------
    # HIGH - multi-step reasoning
    # -----------------------------------------------------
    ("Design and implement a Python API architecture. First compare algorithms, "
     "then explain complexity and performance. It must handle edge cases, "
     "constraints, compatibility, testing, and tradeoffs.", "HIGH"),
    ("Plan a multi step migration of our monolith to microservices: "
     "first assess dependencies, then define service boundaries, then design "
     "the data split, then plan the rollout and rollback strategy.", "HIGH"),
    ("Walk through this proof step by step, justify each inference, "
     "evaluate alternative approaches, and explain where the argument could fail.", "HIGH"),
    ("Analyze this dataset: clean it, engineer features, compare three models, "
     "tune hyperparameters, and justify the final choice with metrics.", "HIGH"),
    ("First diagnose the memory leak, then reproduce it, then propose three fixes, "
     "then evaluate the tradeoffs of each fix, then recommend one.", "HIGH"),
    ("Design a caching strategy: compare eviction policies, model the hit rate, "
     "simulate the latency impact, and justify the final configuration.", "HIGH"),

    # -----------------------------------------------------
    # HIGH - architecture / design
    # -----------------------------------------------------
    ("Design a fault tolerant payment system that handles retries, idempotency, "
     "and reconciliation across multiple providers.", "HIGH"),
    ("Architect a real time analytics pipeline with ingestion, stream processing, "
     "storage, and query layers, and explain the tradeoffs of each technology.", "HIGH"),
    ("Design a multi tenant SaaS database schema with isolation, sharding, "
     "and migration strategies.", "HIGH"),
    ("Create an architecture for an offline first mobile app with sync conflict "
     "resolution and security constraints.", "HIGH"),
    ("Design the infrastructure for a global CDN origin with failover regions, "
     "caching layers, and cost tradeoffs.", "HIGH"),
    ("Propose a system design for a ride matching service with surge pricing, "
     "covering data model, consistency, and scaling concerns.", "HIGH"),

    # -----------------------------------------------------
    # HIGH - difficult coding / debugging
    # -----------------------------------------------------
    ("Debug this race condition in our worker queue: tasks are occasionally "
     "processed twice under load, and the reproducible test is flaky. "
     "Analyze the locking strategy and propose a fix.", "HIGH"),
    ("This React app re renders the entire tree on every keystroke. "
     "Profile the renders, identify the bottleneck, and refactor the state "
     "management without breaking existing behavior.", "HIGH"),
    ("Our SQL query times out on production data volumes. Analyze the execution "
     "plan, redesign the indexes, and rewrite the query to avoid the cartesian join.", "HIGH"),
    ("Implement a thread safe LRU cache with TTL expiry, bounded memory, "
     "and O(1) operations, and prove correctness under concurrent access.", "HIGH"),
    ("Track down this intermittent deadlock between the scheduler and the "
     "connection pool, then redesign the locking order and add regression tests.", "HIGH"),
    ("Optimize this ETL job that processes 50 million rows per night; it must "
     "handle schema drift, partial failures, and exactly once semantics.", "HIGH"),

    # -----------------------------------------------------
    # HIGH - complex analytical prompts
    # -----------------------------------------------------
    ("Build a financial model comparing three pricing strategies over five years, "
     "including churn assumptions, sensitivity analysis, and break even scenarios.", "HIGH"),
    ("Evaluate our market entry options across three regions: analyze regulatory "
     "risk, competitive dynamics, unit economics, and recommend a phased strategy.", "HIGH"),
    ("Assess the tradeoffs of switching our database engine mid project: "
     "migration cost, performance risk, operational complexity, and team impact.", "HIGH"),
    ("Perform a root cause analysis of last month's outage using the incident logs, "
     "timeline, and metrics, then propose systemic fixes with priorities.", "HIGH"),
    ("Compare the total cost of ownership of self hosting versus cloud for the "
     "next three years, modeling growth, failure modes, and engineering time.", "HIGH"),
]

# Order is preserved; the classifier trains deterministically
# with a fixed random_state so results are reproducible.
