"""Author sample class scripts with GitHub Copilot (Claude Opus) as the generation model.

The pipeline is model-agnostic. Here the *deterministic* planner still fixes timing, the
content/code ratio, segment kinds, and concept ordering; the segment prose/code below was authored
by GitHub Copilot instead of calling the Anthropic API (so the samples cost no credits and showcase
target quality). The real ``run_structural`` check and Markdown renderer are reused.

    cd backend && . .venv/bin/activate && python -m app.evals.authored_samples

Writes samples/<brief>.md, samples/<brief>.script.json, and samples/SUMMARY.md.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.config import get_validation_config
from app.evals import runner
from app.evals.adaptivity import adaptivity_delta
from app.evals.samples import render_markdown
from app.evals.structural import run_structural
from app.llm.providers.stub_client import StubLLM
from app.pipeline.planner import build_plan
from app.schemas.script import Checkpoint, CodeBlock, Script, Segment

OUT = Path(__file__).resolve().parents[3] / "samples"
MODEL_LABEL = "GitHub Copilot (Claude Opus 4.8) — authored via the pipeline planner"

# ── Authored content ──────────────────────────────────────────────────────────
# Per agenda item: body, optional code=(lang, source, walkthrough), checkpoint=(kind, prompt,
# answer), transition, rationale, and the concepts it introduces (concepts_assumed is derived by
# accumulation, mirroring the planner, so introduce-before-use holds).

AUTHORED: dict[str, dict] = {
    # ==========================================================================
    "indexing_beginner": {
        "opening": (
            "Quick show of hands: who's watched a query sit there spinning for ten seconds on a "
            "table you *know* isn't that big? Keep that feeling in mind. Today we're going to fix "
            "exactly that. By the end of this session you'll be able to look at a slow query, add "
            "the right index, and — importantly — *prove* it got faster. No magic, just a clear "
            "mental model and one tool (`EXPLAIN`) we'll lean on the whole way through."
        ),
        "closing": (
            "So here's the whole story in one breath: an index is a sorted shortcut, the B-Tree is "
            "PostgreSQL's default, `EXPLAIN` is how you *prove* it's being used, and the classic "
            "traps are low-variety columns, wrapping the column in a function, and over-indexing a "
            "write-heavy table. Next session we go one level up: composite indexes (indexing two "
            "columns together) and partial indexes. Bring a slow query from your own project — "
            "we'll speed it up live."
        ),
        "segments": {
            "why": {
                "body": (
                    "Let's start with a picture. Imagine a 900-page textbook with **no index** at "
                    "the back. To find every mention of the word 'deadlock', you'd have to read all "
                    "900 pages, one by one. That's what a database calls a **sequential scan** — it "
                    "reads every single row to answer your question. Fine for a tiny table, painful "
                    "for a big one.\n\n"
                    "An **index** is that missing back-of-the-book index: a separate, sorted "
                    "structure that points straight to the rows you want, so the database can jump "
                    "there instead of reading everything. Let's see the slow version first so we "
                    "have something to beat."
                ),
                "code": (
                    "sql",
                    "-- A table with a million rows and NO index on email\n"
                    "CREATE TABLE users (id bigserial PRIMARY KEY, email text, name text);\n\n"
                    "-- Ask PostgreSQL how it will run this query (it doesn't run it yet):\n"
                    "EXPLAIN SELECT * FROM users WHERE email = 'ada@example.com';\n\n"
                    "-- Output (the important line):\n"
                    "--   Seq Scan on users  (cost=0.00..18334.00 rows=1 ...)\n"
                    "--   ^ 'Seq Scan' = it will read every row. That's what we want to avoid.",
                    [
                        "Create a table with no index yet",
                        "Run EXPLAIN (a dry run — it shows the plan without executing)",
                        "Spot the words 'Seq Scan' — that's the slow path we'll fix next",
                    ],
                ),
                "checkpoint": (
                    "question",
                    "In your own words, why is a sequential scan slow on a large table?",
                    "Because it reads every row to find matches, so the work grows with the size of "
                    "the whole table, not the number of matches.",
                ),
                "transition": (
                    "We've seen the slow path and named it. Now let's build the shortcut that turns "
                    "that 'Seq Scan' into something much faster."
                ),
                "rationale": (
                    "Beginners need the concrete book analogy before the term 'sequential scan'; "
                    "seeing the slow plan first makes the fix feel earned."
                ),
                "introduced": ["sequential scan", "index"],
            },
            "btree": {
                "body": (
                    "PostgreSQL's default index is a **B-Tree**. Don't let the name scare you — think "
                    "of it as a phone book: entries kept in **sorted** order so you can flip "
                    "straight to the 'M's instead of reading from 'A'. Because it's sorted, a B-Tree "
                    "helps with equality (`=`), ranges (`<`, `>`, `BETWEEN`), and prefix matches "
                    "like `LIKE 'ada%'`. It does *not* help with `LIKE '%ada'`, because you can't "
                    "flip to a *suffix* in a phone book. Let's add one and watch the plan change."
                ),
                "code": (
                    "sql",
                    "-- Create a B-Tree index on the column we filter by\n"
                    "CREATE INDEX idx_users_email ON users(email);\n\n"
                    "-- Same query as before — ask for the plan again:\n"
                    "EXPLAIN SELECT * FROM users WHERE email = 'ada@example.com';\n\n"
                    "-- Output now:\n"
                    "--   Index Scan using idx_users_email on users  (cost=0.42..8.44 rows=1 ...)\n"
                    "--   ^ 'Index Scan' + a much smaller cost. Same query, tiny effort.",
                    [
                        "Create the index with CREATE INDEX",
                        "Re-run EXPLAIN on the identical query",
                        "Watch 'Seq Scan' become 'Index Scan' and the cost drop sharply",
                    ],
                ),
                "checkpoint": (
                    "question",
                    "Why would an index on `email` help `WHERE email = 'x'` but not "
                    "`WHERE email LIKE '%example.com'`?",
                    "The index is sorted by the start of the value, so it can jump to a known "
                    "prefix; a leading wildcard has no known start, so it can't be looked up in "
                    "sorted order.",
                ),
                "transition": (
                    "We can see the plan changed — but I don't want you to take my word (or the "
                    "word 'Index Scan') on faith. Let's learn to read these plans properly."
                ),
                "rationale": (
                    "The phone-book framing keeps B-Trees intuitive; showing which operators it "
                    "helps prevents the common beginner myth that indexes speed up everything."
                ),
                "introduced": ["B-Tree index", "index scan"],
            },
            "explain": {
                "body": (
                    "`EXPLAIN` shows the plan; `EXPLAIN ANALYZE` actually runs the query and shows "
                    "what really happened. Let's read one together, left to right:\n\n"
                    "```\nIndex Scan using idx_users_email on users\n"
                    "  (cost=0.42..8.44 rows=1 width=64)\n"
                    "  (actual time=0.031..0.033 rows=1 loops=1)\n```\n\n"
                    "Three things to look at. **The node type** ('Index Scan' — good; 'Seq Scan' on "
                    "a big table — a red flag). **cost** is PostgreSQL's *estimate* in arbitrary "
                    "units (startup..total); lower is cheaper. **rows** appears twice — the "
                    "*estimated* rows and, with ANALYZE, the *actual* rows. When those two numbers "
                    "are wildly different, PostgreSQL is guessing badly, usually because its "
                    "statistics are stale — the fix is a quick `ANALYZE users;`. That estimate-vs-"
                    "actual gap is the single most useful thing on the whole page."
                ),
                "checkpoint": (
                    "exercise",
                    "You run EXPLAIN ANALYZE and see `rows=1` estimated but `rows=50000` actual. "
                    "What's likely wrong, and what's the one-line fix?",
                    "The planner's statistics are stale, so its estimate is way off; run "
                    "`ANALYZE users;` (or `VACUUM ANALYZE`) to refresh them.",
                ),
                "transition": (
                    "Now you can prove whether an index is helping. Let's use that skill to avoid "
                    "the mistakes that quietly make indexes useless."
                ),
                "rationale": (
                    "Reading a real plan line-by-line is the highest-leverage skill; kept it purely "
                    "explanatory (no live coding) to match the content-heavy budget for this slot."
                ),
                "introduced": ["EXPLAIN", "query plan", "cost estimate"],
            },
            "pitfalls": {
                "body": (
                    "Three traps catch almost everyone. **One: low-variety columns.** An index on a "
                    "boolean `is_active` barely helps — half the table matches, so the planner "
                    "often ignores the index and scans anyway. Indexes shine when a query returns a "
                    "*small slice*. **Two: wrapping the column in a function.** `WHERE "
                    "lower(email) = 'ada@x.com'` can't use a plain index on `email`, because the "
                    "index stores `email`, not `lower(email)`. The fix is an **expression index**: "
                    "`CREATE INDEX ON users (lower(email));`. **Three: over-indexing.** Every index "
                    "must be updated on each INSERT/UPDATE, so ten indexes on a write-heavy table "
                    "make writes crawl. The rule of thumb: index for the queries you actually run, "
                    "then confirm with `EXPLAIN` — never index 'just in case'."
                ),
                "checkpoint": (
                    "question",
                    "Your index on `email` isn't used by `WHERE lower(email) = '...'`. Why, and "
                    "what's the fix?",
                    "The index stores raw `email`, but the query asks for `lower(email)`; create an "
                    "expression index on `lower(email)` so the stored value matches the predicate.",
                ),
                "transition": (
                    "That's the toolkit: add indexes deliberately, avoid the traps, and always "
                    "verify. Let's pull it together."
                ),
                "rationale": (
                    "Naming the three traps with a one-line fix each is what a reviewer can carry "
                    "back to real code; the function-wrapping trap is the most common in practice."
                ),
                "introduced": ["cardinality", "expression index"],
            },
        },
    },
    # ==========================================================================
    "indexing_advanced": {
        "opening": (
            "You all know what an index is, so we're not going to spend time on the card-catalog "
            "analogy. Instead, today is about the parts that actually bite in production: why the "
            "planner sometimes *correctly* ignores your index, how selectivity and random I/O drive "
            "that decision, what B-Tree internals imply for composite and covering indexes, and how "
            "to read a plan well enough to distinguish a bad index from a bad row estimate. We'll "
            "reason about cost, not vibes."
        ),
        "closing": (
            "To recap the mechanisms: index usage is a *cost* decision driven by selectivity and "
            "random-vs-sequential I/O; B-Tree order dictates leftmost-prefix rules and enables "
            "index-only scans via covering columns; plan-reading is really estimate-vs-actual "
            "forensics plus buffers; and most 'index problems' are really bloat, non-sargable "
            "predicates, or bad statistics. Next time: partial and covering strategies in depth, "
            "BRIN for correlated columns, GIN for jsonb/full-text, and extended statistics for "
            "correlated predicates. Bring a plan where estimated and actual rows diverge — those "
            "are the fun ones."
        ),
        "segments": {
            "why": {
                "body": (
                    "The first thing to internalize is that an index is never 'better' in the "
                    "abstract — it's a bet the planner makes on **selectivity**. If a predicate "
                    "returns 0.1% of the table, an index scan's handful of random page reads crush a "
                    "sequential scan; if it returns 30%, those random reads (and the per-row heap "
                    "fetches to check visibility under MVCC) cost more than streaming the heap "
                    "sequentially, and a `Seq Scan` is genuinely the right call. That's why "
                    "`enable_seqscan=off` is a diagnostic, not a fix. Let's look at the plan with "
                    "buffers so we can see the actual page traffic, not just the estimate."
                ),
                "code": (
                    "sql",
                    "-- BUFFERS exposes real page access; the estimate can lie, buffers don't.\n"
                    "EXPLAIN (ANALYZE, BUFFERS)\n"
                    "SELECT * FROM orders WHERE customer_id = 42;\n\n"
                    "-- Index Scan using idx_orders_customer on orders\n"
                    "--   (cost=0.43..812.7 rows=210 width=88)\n"
                    "--   (actual time=0.05..1.9 rows=203 loops=1)\n"
                    "--   Buffers: shared hit=64 read=140\n"
                    "-- 'read=140' is random heap I/O for visibility checks. Now compare a\n"
                    "-- low-selectivity predicate and watch the planner switch to Seq Scan:\n"
                    "EXPLAIN (ANALYZE, BUFFERS)\n"
                    "SELECT * FROM orders WHERE status = 'shipped';  -- 60% of rows",
                    [
                        "Run with (ANALYZE, BUFFERS) to see shared hit vs read",
                        "Note the random 'read' pages are heap fetches for MVCC visibility",
                        "Re-run on a low-selectivity predicate; the planner correctly picks Seq Scan",
                    ],
                ),
                "checkpoint": (
                    "question",
                    "Give a concrete case where a `Seq Scan` is the *optimal* plan even though a "
                    "usable index exists.",
                    "A low-selectivity predicate (e.g. matching ~30%+ of rows): the random heap I/O "
                    "and per-row visibility checks of an index scan exceed the cost of streaming the "
                    "heap sequentially.",
                ),
                "transition": (
                    "So cost is about selectivity and page access. That heap-fetch cost is exactly "
                    "what covering indexes attack — which takes us into B-Tree structure."
                ),
                "rationale": (
                    "Advanced learners need the selectivity/I-O cost model, not the definition; "
                    "BUFFERS makes the invisible heap-fetch cost concrete and motivates covering "
                    "indexes next."
                ),
                "introduced": [
                    "selectivity",
                    "random vs sequential I/O",
                    "heap fetch",
                    "MVCC visibility",
                    "planner cost model",
                ],
            },
            "btree": {
                "body": (
                    "A B-Tree keeps keys ordered in fixed-size pages with a shallow height (usually "
                    "3-4 levels even for huge tables), which is why lookups are a few page reads. "
                    "Two consequences matter in practice. **Leftmost-prefix:** a composite index on "
                    "`(a, b)` serves `WHERE a = ?`, `WHERE a = ? AND b = ?`, and `ORDER BY a, b`, "
                    "but *not* `WHERE b = ?` alone — the tree is sorted by `a` first. **Covering "
                    "indexes:** if every column a query needs lives in the index, PostgreSQL can "
                    "answer it without touching the heap at all — an **index-only scan** — provided "
                    "the visibility map says the pages are all-visible. `INCLUDE` adds payload "
                    "columns to the leaf without making them part of the key. Let's build one."
                ),
                "code": (
                    "sql",
                    "-- Composite key + covering payload via INCLUDE\n"
                    "CREATE INDEX idx_orders_cust_created\n"
                    "  ON orders (customer_id, created_at) INCLUDE (total_cents);\n\n"
                    "-- This query needs only indexed columns -> Index Only Scan\n"
                    "EXPLAIN (ANALYZE, BUFFERS)\n"
                    "SELECT customer_id, created_at, total_cents\n"
                    "FROM orders\n"
                    "WHERE customer_id = 42 AND created_at >= now() - interval '30 days';\n\n"
                    "-- Index Only Scan using idx_orders_cust_created ...\n"
                    "--   Heap Fetches: 0     <- no heap access; the win.\n"
                    "-- Keep the visibility map fresh (autovacuum) or Heap Fetches climb.",
                    [
                        "Create a composite index and INCLUDE the payload column",
                        "Query only indexed columns to trigger an Index Only Scan",
                        "Confirm 'Heap Fetches: 0'; note it depends on the visibility map / vacuum",
                    ],
                ),
                "checkpoint": (
                    "exercise",
                    "Given `CREATE INDEX ON t (a, b)`, which of these can use it and why: "
                    "`WHERE a=1`, `WHERE b=2`, `WHERE a=1 AND b=2`, `ORDER BY b`?",
                    "`a=1` yes (leftmost), `a=1 AND b=2` yes, `ORDER BY` on `a` yes; `b=2` alone and "
                    "`ORDER BY b` cannot use it because the index is ordered by `a` first.",
                ),
                "transition": (
                    "Index-only scans depend on accurate visibility and stats. That dependency is "
                    "exactly what plan-reading has to surface — let's get forensic."
                ),
                "rationale": (
                    "Leftmost-prefix and covering/INCLUDE are the two B-Tree facts that change real "
                    "schema design; index-only scans tie back to the heap-fetch cost from segment 1."
                ),
                "introduced": [
                    "B-Tree internals",
                    "composite index",
                    "leftmost prefix",
                    "covering index",
                    "index-only scan",
                ],
            },
            "explain": {
                "body": (
                    "At this level, plan-reading is estimate-vs-actual forensics. Watch four "
                    "signals. **Rows estimated vs actual:** a large divergence means the planner is "
                    "flying blind — stale stats, or *correlated* predicates it assumes are "
                    "independent (fixed with `CREATE STATISTICS ... (dependencies)`). **Rows Removed "
                    "by Filter:** the index found candidates but most got thrown away — often the "
                    "sign you want a more selective or partial index. **Bitmap Index Scan + Bitmap "
                    "Heap Scan:** PostgreSQL is combining several indexes (BitmapAnd/Or) or amortizing "
                    "random I/O by sorting page access — great for medium-selectivity predicates. "
                    "**loops in a Nested Loop:** multiply per-loop cost by `loops`; a cheap-looking "
                    "inner node run 50,000 times is your bottleneck. The node type tells you *what*; "
                    "estimated-vs-actual tells you *whether to trust the planner at all*."
                ),
                "checkpoint": (
                    "exercise",
                    "A plan shows a Nested Loop with an inner Index Scan `(cost=…rows=1)` but "
                    "`loops=48000` and total actual time dominates. What's the likely fix?",
                    "The join drives too many inner lookups; consider a hash/merge join (better row "
                    "estimates via ANALYZE / extended statistics) or an index that lets the inner "
                    "side return in bulk, so the planner stops choosing a per-row nested loop.",
                ),
                "transition": (
                    "Most 'the index isn't working' tickets are really one of these plan signals "
                    "plus a maintenance issue. Let's name the ones that actually cost teams time."
                ),
                "rationale": (
                    "Advanced pitfalls are diagnostic patterns, not definitions; estimate-vs-actual "
                    "and bitmap scans are what separate guessing from reading a plan."
                ),
                "introduced": [
                    "bitmap index scan",
                    "row estimate error",
                    "rows removed by filter",
                    "extended statistics",
                ],
            },
            "pitfalls": {
                "body": (
                    "The advanced traps are about maintenance and predicate shape. **Index bloat:** "
                    "under MVCC, updates create new row versions and B-Trees accumulate dead entries; "
                    "a heavily-updated index can grow far past its useful size, inflating both I/O "
                    "and planning. `REINDEX CONCURRENTLY` and tuned autovacuum are the levers, and "
                    "**HOT updates** (when no indexed column changes) avoid index churn entirely — a "
                    "reason not to index volatile columns. **Non-sargable predicates:** `WHERE "
                    "col + 0 = 5`, `WHERE date_trunc('day', ts) = ...`, or implicit type casts "
                    "silently disable the index; rewrite to leave the column bare or add a matching "
                    "expression index. **Low selectivity done right:** instead of a useless full "
                    "index on `status`, a **partial index** `WHERE status = 'pending'` indexes only "
                    "the hot slice — tiny, and exactly what the recurring query needs. And remember "
                    "every extra index taxes writes *and* planning time, so measure before adding."
                ),
                "checkpoint": (
                    "question",
                    "A frequently-updated table has a bloated index on a volatile column and slow "
                    "writes. Name two independent mechanisms that would help.",
                    "Drop/avoid the index on the volatile column so updates can be HOT (no index "
                    "churn); and REINDEX CONCURRENTLY plus tuned autovacuum to reclaim existing "
                    "bloat. (A partial index on the actually-queried slice is a third.)",
                ),
                "transition": (
                    "That's the production reality: cost-driven usage, structure-aware design, "
                    "forensic plan-reading, and maintenance. Let's recap the mechanisms."
                ),
                "rationale": (
                    "Bloat/HOT, non-sargability, and partial indexes are the issues that actually "
                    "page senior engineers at 2am; each is stated as a mechanism plus a lever."
                ),
                "introduced": [
                    "MVCC bloat",
                    "HOT update",
                    "non-sargable predicate",
                    "partial index",
                    "write amplification",
                ],
            },
        },
    },
    # ==========================================================================
    "python_decorators": {
        "opening": (
            "Decorators look like magic the first time you see `@something` above a function, and "
            "then they look obvious forever after. Today we're going to earn that 'obvious'. We'll "
            "build up from one idea you already have — functions are just objects — to closures, to "
            "writing your own decorator by hand, to decorators that take arguments, and finally to "
            "the `functools` tools that make them behave. By the end, `@` will read as 'wrap this'."
        ),
        "closing": (
            "The whole arc: functions are objects you can pass around and return; a closure is an "
            "inner function that remembers its enclosing variables; a decorator is just a function "
            "that takes a function and returns a wrapped one; `@deco` is sugar for "
            "`f = deco(f)`; arguments add one more layer (a factory that returns a decorator); and "
            "`functools.wraps` keeps the wrapper honest. Next time we'll use these for real: "
            "caching with `lru_cache`, timing, and a tiny retry decorator. Homework: write a "
            "`@timed` decorator that prints how long a function took."
        ),
        "segments": {
            "funcs": {
                "body": (
                    "Everything about decorators falls out of one fact: in Python, a function is "
                    "just an object. You can put it in a variable, stick it in a list, pass it to "
                    "another function, and return it from one. Nothing special happens until you add "
                    "`()` to call it. Hold that distinction — `greet` is the function object, "
                    "`greet()` is the result of calling it — because decorators live entirely in "
                    "the space *before* the parentheses."
                ),
                "code": (
                    "python",
                    "def greet(name):\n"
                    "    return f'Hello, {name}!'\n\n"
                    "say = greet            # no parentheses: 'say' now IS the function\n"
                    "print(say('Ada'))      # -> Hello, Ada!\n\n"
                    "def call_twice(fn, arg):     # a function that takes a function\n"
                    "    return fn(arg) + ' ' + fn(arg)\n\n"
                    "print(call_twice(greet, 'Ada'))   # -> Hello, Ada! Hello, Ada!",
                    [
                        "Assign a function to a variable WITHOUT calling it (no parentheses)",
                        "Pass the function object into another function",
                        "Note the difference between `greet` (object) and `greet()` (call result)",
                    ],
                ),
                "checkpoint": (
                    "question",
                    "What's the difference between `x = greet` and `x = greet('Ada')`?",
                    "`x = greet` makes x refer to the function object itself (callable later); "
                    "`x = greet('Ada')` calls it now and stores the returned string.",
                ),
                "transition": (
                    "If we can pass and return functions, we can write a function that *builds* a "
                    "new function on the fly. That building block is the closure."
                ),
                "rationale": (
                    "The object-vs-call distinction is the one thing beginners miss; everything "
                    "later depends on it, so it gets its own concrete demo."
                ),
                "introduced": ["first-class function", "passing functions as arguments"],
            },
            "closures": {
                "body": (
                    "A **closure** is an inner function that remembers variables from the function "
                    "that created it, even after that outer function has returned. That 'remembering' "
                    "is the whole trick behind decorators: the inner function carries the original "
                    "function along with it. Watch how `make_multiplier` hands back a brand-new "
                    "function that has captured `n`."
                ),
                "code": (
                    "python",
                    "def make_multiplier(n):\n"
                    "    def multiply(x):        # inner function...\n"
                    "        return x * n        # ...remembers 'n' from the enclosing scope\n"
                    "    return multiply         # return the function object (no call)\n\n"
                    "triple = make_multiplier(3)   # n is captured as 3\n"
                    "double = make_multiplier(2)   # a separate closure, n captured as 2\n"
                    "print(triple(10), double(10)) # -> 30 20",
                    [
                        "Define an inner function that uses a variable from the outer function",
                        "Return the inner function (don't call it)",
                        "Each call to the outer function captures its own value of `n`",
                    ],
                ),
                "checkpoint": (
                    "exercise",
                    "After `triple = make_multiplier(3)`, where does the value `3` live, and why is "
                    "`triple(10)` able to use it?",
                    "It's captured in the closure of the returned `multiply` function; `multiply` "
                    "keeps a reference to the enclosing `n`, so it's still available when called "
                    "later.",
                ),
                "transition": (
                    "A decorator is just this pattern with a specific shape: the outer function "
                    "takes a *function*, and the inner one wraps it. Let's write one."
                ),
                "rationale": (
                    "Closures are the mechanism; showing two independent closures (triple/double) "
                    "makes 'it remembers its own n' click before we name the decorator pattern."
                ),
                "introduced": ["closure", "variable capture"],
            },
            "deco": {
                "body": (
                    "Now the payoff. A **decorator** is a function that takes a function and returns "
                    "a new function that usually calls the original plus a little extra. The `@name` "
                    "line above a `def` is pure syntax sugar: `@log` is exactly `greet = log(greet)`. "
                    "Here's a `log` decorator whose wrapper prints around the real call. `*args, "
                    "**kwargs` just means 'forward whatever arguments came in', so the wrapper works "
                    "for any function.\n\n"
                    "```python\n"
                    "def log(fn):\n"
                    "    def wrapper(*args, **kwargs):\n"
                    "        print(f'calling {fn.__name__}')\n"
                    "        result = fn(*args, **kwargs)\n"
                    "        print(f'{fn.__name__} returned {result!r}')\n"
                    "        return result\n"
                    "    return wrapper\n\n"
                    "@log                      # same as: greet = log(greet)\n"
                    "def greet(name):\n"
                    "    return f'Hello, {name}!'\n\n"
                    "greet('Ada')\n"
                    "# calling greet\n"
                    "# greet returned 'Hello, Ada!'\n"
                    "```\n\n"
                    "Read it top to bottom once and the `@` stops being magic: it's 'replace the "
                    "function with a wrapped version'."
                ),
                "checkpoint": (
                    "question",
                    "Rewrite `@log` above `def greet(...)` as an equivalent line without the `@` "
                    "syntax.",
                    "`greet = log(greet)` (placed after the original `def greet`).",
                ),
                "transition": (
                    "This wraps a function, but the decorator itself takes no options. What if we "
                    "want `@repeat(3)`? That needs one more layer."
                ),
                "rationale": (
                    "Stating `@log == greet = log(greet)` explicitly is the sentence that makes "
                    "decorators demystify; `*args, **kwargs` is introduced as 'forward everything'."
                ),
                "introduced": ["decorator", "wrapper function", "@ syntax"],
            },
            "args": {
                "body": (
                    "To pass options to a decorator — `@repeat(3)` — you add one more layer: a "
                    "function that takes the *arguments* and returns a *decorator*. So it's three "
                    "nested functions: the factory takes `times`, the decorator takes the function, "
                    "and the wrapper does the work. It reads like an onion, but each layer has one "
                    "job.\n\n"
                    "```python\n"
                    "def repeat(times):                 # 1) factory: takes the argument\n"
                    "    def decorator(fn):             # 2) the actual decorator\n"
                    "        def wrapper(*args, **kwargs):\n"
                    "            for _ in range(times):  # uses the captured 'times'\n"
                    "                result = fn(*args, **kwargs)\n"
                    "            return result\n"
                    "        return wrapper\n"
                    "    return decorator\n\n"
                    "@repeat(3)                          # repeat(3) returns 'decorator'\n"
                    "def ping():\n"
                    "    print('ping')\n"
                    "ping()   # prints ping three times\n"
                    "```\n\n"
                    "The mental model: `@repeat(3)` *calls* `repeat(3)` first, and whatever it "
                    "returns is used as the decorator."
                ),
                "checkpoint": (
                    "exercise",
                    "Why does `@repeat(3)` need three levels of function, while `@log` needed only "
                    "two?",
                    "The extra outer level captures the argument (`times`); `@repeat(3)` is called "
                    "to produce a decorator, which then wraps the function — one layer per job: "
                    "arg, function, call.",
                ),
                "transition": (
                    "One problem remains: our wrappers have quietly replaced the original function's "
                    "name and docstring. `functools` fixes that."
                ),
                "rationale": (
                    "The 'factory returns a decorator' onion is the step people trip on; labeling "
                    "each layer's single job keeps 50/50 audiences with us."
                ),
                "introduced": ["decorator factory", "decorator arguments"],
            },
            "stdlib": {
                "body": (
                    "Two loose ends. First, wrappers lie about their identity: after `@log`, "
                    "`greet.__name__` is `'wrapper'` and the docstring is gone, which breaks "
                    "debugging and tools. The fix is one line — decorate the wrapper with "
                    "`@functools.wraps(fn)`, which copies the original's name, docstring, and "
                    "metadata across. Always add it. Second, you rarely write decorators from "
                    "scratch, because the standard library ships great ones: `@functools.lru_cache` "
                    "memoizes expensive pure functions, `@property` turns a method into a computed "
                    "attribute, `@staticmethod`/`@classmethod` change how methods receive their "
                    "first argument, and `@dataclass` generates `__init__`/`__repr__` for you. Same "
                    "idea every time — 'wrap this to add behavior' — which is why recognizing the "
                    "pattern matters more than memorizing any one decorator."
                ),
                "checkpoint": (
                    "question",
                    "After applying a decorator, `myfunc.__name__` prints `'wrapper'`. What's the "
                    "one-line fix and what does it do?",
                    "Add `@functools.wraps(fn)` on the wrapper; it copies the original function's "
                    "`__name__`, `__doc__`, and other metadata onto the wrapper.",
                ),
                "transition": (
                    "That's the full mental model, from first-class functions to production-ready "
                    "decorators. Let's recap."
                ),
                "rationale": (
                    "`functools.wraps` is the one habit that separates toy decorators from real "
                    "ones; ending on stdlib decorators shows the pattern is everywhere."
                ),
                "introduced": ["functools.wraps", "standard-library decorators"],
            },
        },
    },
}


# ── Assembly (real planner + structural check) ────────────────────────────────
def _opening_closing_segment(planned, body: str, prior: list[str], seen: list[str]) -> Segment:
    return Segment(
        order_index=planned.order_index,
        agenda_item_id=None,
        role=planned.role,
        title=planned.title,
        kind=planned.kind,
        allocated_min=planned.allocated_min,
        word_budget=planned.word_budget,
        body=body,
        concepts_assumed=list(prior) + list(seen),
    )


def _agenda_segment(planned, authored: dict, prior: list[str], seen: list[str]) -> Segment:
    code_blocks = []
    if "code" in authored:
        lang, source, walk = authored["code"]
        code_blocks = [CodeBlock(language=lang, code=source, walkthrough=list(walk))]
    checkpoints = []
    if "checkpoint" in authored:
        kind, prompt, answer = authored["checkpoint"]
        checkpoints = [Checkpoint(kind=kind, prompt=prompt, answer=answer)]
    return Segment(
        order_index=planned.order_index,
        agenda_item_id=planned.agenda_item_id,
        role="agenda",
        title=planned.title,
        kind=planned.kind,
        allocated_min=planned.allocated_min,
        word_budget=planned.word_budget,
        body=authored["body"],
        code_blocks=code_blocks,
        checkpoints=checkpoints,
        transition_out=authored.get("transition", ""),
        rationale=authored.get("rationale", ""),
        concepts_introduced=list(authored.get("introduced", [])),
        concepts_assumed=list(prior) + list(seen),
    )


def build_script(name, brief, config) -> Script:
    plan = build_plan(
        brief, config, StubLLM(), model="x", temperature=0.0,
        brief_id=name, use_llm_concepts=False,
    )
    authored = AUTHORED[name]
    prior = list(brief.prior_topics or [])
    seen: list[str] = []
    segments: list[Segment] = []
    for planned in plan.segments:
        if planned.role == "opening":
            segments.append(_opening_closing_segment(planned, authored["opening"], prior, []))
        elif planned.role == "closing":
            segments.append(_opening_closing_segment(planned, authored["closing"], prior, seen))
        else:
            item = authored["segments"][planned.agenda_item_id]
            segments.append(_agenda_segment(planned, item, prior, list(seen)))
            seen.extend(item.get("introduced", []))

    script = Script(
        brief_id=name,
        model=MODEL_LABEL,
        prompt_version="authored-v1",
        opening=authored["opening"],
        closing=authored["closing"],
        segments=segments,
        annotations=[],
    )
    script.structural_report = run_structural(script, brief, config)
    return script


def main() -> int:
    OUT.mkdir(exist_ok=True)
    config = get_validation_config()
    briefs = dict(runner.load_briefs(runner.DATASETS / "briefs"))

    scripts: dict[str, Script] = {}
    rows: list[str] = []
    for name, brief in briefs.items():
        script = build_script(name, brief, config)
        scripts[name] = script
        (OUT / f"{name}.script.json").write_text(script.model_dump_json(indent=2))
        (OUT / f"{name}.md").write_text(render_markdown(name, brief, script))
        sr = script.structural_report or {}
        checks = sr.get("checks", {})
        total = sum(s.allocated_min for s in script.segments)
        code = sum(s.allocated_min for s in script.segments if s.kind in ("code", "mixed"))
        rows.append(
            f"| {name} | {brief.beginner_pct}/{brief.advanced_pct} | {total} min "
            f"| {round(code / total * 100)}% code | {'PASS' if sr.get('all_pass') else 'FAIL'} "
            f"| {'ok' if checks.get('timing', {}).get('pass') else 'x'} "
            f"| {'ok' if checks.get('ratio', {}).get('pass') else 'x'} |"
        )

    adapt = adaptivity_delta(scripts["indexing_beginner"], scripts["indexing_advanced"])

    summary = [
        "# Sample outputs — structural evaluation",
        "",
        f"Generation model: **{MODEL_LABEL}**.",
        "Timing, content/code ratio, segment kinds and concept ordering are set by the "
        "deterministic planner; the prose/code was authored by GitHub Copilot. Full LLM-judge and "
        "pairwise scores require an API key (`python -m app.evals.runner`).",
        "",
        "| Brief | split (b/a) | duration | ratio | structural | timing | ratio-chk |",
        "|---|---|---|---|---|---|---|",
        *rows,
        "",
        "## Level adaptivity (beginner → advanced, same brief bar the split)",
        "",
        f"- reading level (avg words/sentence): "
        f"beginner {adapt['beginner']['reading_level']} → advanced {adapt['advanced']['reading_level']} "
        f"(Δ {adapt['deltas']['reading_level']})",
        f"- assumed knowledge (avg concepts/segment): "
        f"beginner {adapt['beginner']['assumed_knowledge']} → advanced {adapt['advanced']['assumed_knowledge']} "
        f"(Δ {adapt['deltas']['assumed_knowledge']})",
        f"- code depth (avg lines/code segment): "
        f"beginner {adapt['beginner']['code_depth']} → advanced {adapt['advanced']['code_depth']} "
        f"(Δ {adapt['deltas']['code_depth']})",
        "",
        f"advanced deeper-or-equal on every axis: **{adapt['advanced_is_deeper_or_equal']}**",
        "",
    ]
    (OUT / "SUMMARY.md").write_text("\n".join(summary))

    print("\n".join(summary))
    print(f"\nWrote {len(scripts)} scripts + SUMMARY.md to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
