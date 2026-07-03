# Class script — Indexing in PostgreSQL

*Audience 20% beginner / 80% advanced · 90 min · content/code 60/40 · brief: `indexing_advanced`*

**Faithfulness self-check:** PASS

## Opening & framing  _(content, 4 min)_

You all know what an index is, so we're not going to spend time on the card-catalog analogy. Instead, today is about the parts that actually bite in production: why the planner sometimes *correctly* ignores your index, how selectivity and random I/O drive that decision, what B-Tree internals imply for composite and covering indexes, and how to read a plan well enough to distinguish a bad index from a bad row estimate. We'll reason about cost, not vibes.

## Why indexes matter  _(code, 18 min)_

The first thing to internalize is that an index is never 'better' in the abstract — it's a bet the planner makes on **selectivity**. If a predicate returns 0.1% of the table, an index scan's handful of random page reads crush a sequential scan; if it returns 30%, those random reads (and the per-row heap fetches to check visibility under MVCC) cost more than streaming the heap sequentially, and a `Seq Scan` is genuinely the right call. That's why `enable_seqscan=off` is a diagnostic, not a fix. Let's look at the plan with buffers so we can see the actual page traffic, not just the estimate.

```sql
-- BUFFERS exposes real page access; the estimate can lie, buffers don't.
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM orders WHERE customer_id = 42;

-- Index Scan using idx_orders_customer on orders
--   (cost=0.43..812.7 rows=210 width=88)
--   (actual time=0.05..1.9 rows=203 loops=1)
--   Buffers: shared hit=64 read=140
-- 'read=140' is random heap I/O for visibility checks. Now compare a
-- low-selectivity predicate and watch the planner switch to Seq Scan:
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM orders WHERE status = 'shipped';  -- 60% of rows
```
- Run with (ANALYZE, BUFFERS) to see shared hit vs read
- Note the random 'read' pages are heap fetches for MVCC visibility
- Re-run on a low-selectivity predicate; the planner correctly picks Seq Scan

> **Checkpoint (question):** Give a concrete case where a `Seq Scan` is the *optimal* plan even though a usable index exists.
>
> _Expected:_ A low-selectivity predicate (e.g. matching ~30%+ of rows): the random heap I/O and per-row visibility checks of an index scan exceed the cost of streaming the heap sequentially.

_Why this: Advanced learners need the selectivity/I-O cost model, not the definition; BUFFERS makes the invisible heap-fetch cost concrete and motivates covering indexes next._

→ So cost is about selectivity and page access. That heap-fetch cost is exactly what covering indexes attack — which takes us into B-Tree structure.

## B-Tree indexes  _(code, 18 min)_

A B-Tree keeps keys ordered in fixed-size pages with a shallow height (usually 3-4 levels even for huge tables), which is why lookups are a few page reads. Two consequences matter in practice. **Leftmost-prefix:** a composite index on `(a, b)` serves `WHERE a = ?`, `WHERE a = ? AND b = ?`, and `ORDER BY a, b`, but *not* `WHERE b = ?` alone — the tree is sorted by `a` first. **Covering indexes:** if every column a query needs lives in the index, PostgreSQL can answer it without touching the heap at all — an **index-only scan** — provided the visibility map says the pages are all-visible. `INCLUDE` adds payload columns to the leaf without making them part of the key. Let's build one.

```sql
-- Composite key + covering payload via INCLUDE
CREATE INDEX idx_orders_cust_created
  ON orders (customer_id, created_at) INCLUDE (total_cents);

-- This query needs only indexed columns -> Index Only Scan
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, created_at, total_cents
FROM orders
WHERE customer_id = 42 AND created_at >= now() - interval '30 days';

-- Index Only Scan using idx_orders_cust_created ...
--   Heap Fetches: 0     <- no heap access; the win.
-- Keep the visibility map fresh (autovacuum) or Heap Fetches climb.
```
- Create a composite index and INCLUDE the payload column
- Query only indexed columns to trigger an Index Only Scan
- Confirm 'Heap Fetches: 0'; note it depends on the visibility map / vacuum

> **Checkpoint (exercise):** Given `CREATE INDEX ON t (a, b)`, which of these can use it and why: `WHERE a=1`, `WHERE b=2`, `WHERE a=1 AND b=2`, `ORDER BY b`?
>
> _Expected:_ `a=1` yes (leftmost), `a=1 AND b=2` yes, `ORDER BY` on `a` yes; `b=2` alone and `ORDER BY b` cannot use it because the index is ordered by `a` first.

_Why this: Leftmost-prefix and covering/INCLUDE are the two B-Tree facts that change real schema design; index-only scans tie back to the heap-fetch cost from segment 1._

→ Index-only scans depend on accurate visibility and stats. That dependency is exactly what plan-reading has to surface — let's get forensic.

## Reading EXPLAIN plans  _(content, 24 min)_

At this level, plan-reading is estimate-vs-actual forensics. Watch four signals. **Rows estimated vs actual:** a large divergence means the planner is flying blind — stale stats, or *correlated* predicates it assumes are independent (fixed with `CREATE STATISTICS ... (dependencies)`). **Rows Removed by Filter:** the index found candidates but most got thrown away — often the sign you want a more selective or partial index. **Bitmap Index Scan + Bitmap Heap Scan:** PostgreSQL is combining several indexes (BitmapAnd/Or) or amortizing random I/O by sorting page access — great for medium-selectivity predicates. **loops in a Nested Loop:** multiply per-loop cost by `loops`; a cheap-looking inner node run 50,000 times is your bottleneck. The node type tells you *what*; estimated-vs-actual tells you *whether to trust the planner at all*.

> **Checkpoint (exercise):** A plan shows a Nested Loop with an inner Index Scan `(cost=…rows=1)` but `loops=48000` and total actual time dominates. What's the likely fix?
>
> _Expected:_ The join drives too many inner lookups; consider a hash/merge join (better row estimates via ANALYZE / extended statistics) or an index that lets the inner side return in bulk, so the planner stops choosing a per-row nested loop.

_Why this: Advanced pitfalls are diagnostic patterns, not definitions; estimate-vs-actual and bitmap scans are what separate guessing from reading a plan._

→ Most 'the index isn't working' tickets are really one of these plan signals plus a maintenance issue. Let's name the ones that actually cost teams time.

## Common indexing pitfalls  _(content, 23 min)_

The advanced traps are about maintenance and predicate shape. **Index bloat:** under MVCC, updates create new row versions and B-Trees accumulate dead entries; a heavily-updated index can grow far past its useful size, inflating both I/O and planning. `REINDEX CONCURRENTLY` and tuned autovacuum are the levers, and **HOT updates** (when no indexed column changes) avoid index churn entirely — a reason not to index volatile columns. **Non-sargable predicates:** `WHERE col + 0 = 5`, `WHERE date_trunc('day', ts) = ...`, or implicit type casts silently disable the index; rewrite to leave the column bare or add a matching expression index. **Low selectivity done right:** instead of a useless full index on `status`, a **partial index** `WHERE status = 'pending'` indexes only the hot slice — tiny, and exactly what the recurring query needs. And remember every extra index taxes writes *and* planning time, so measure before adding.

> **Checkpoint (question):** A frequently-updated table has a bloated index on a volatile column and slow writes. Name two independent mechanisms that would help.
>
> _Expected:_ Drop/avoid the index on the volatile column so updates can be HOT (no index churn); and REINDEX CONCURRENTLY plus tuned autovacuum to reclaim existing bloat. (A partial index on the actually-queried slice is a third.)

_Why this: Bloat/HOT, non-sargability, and partial indexes are the issues that actually page senior engineers at 2am; each is stated as a mechanism plus a lever._

→ That's the production reality: cost-driven usage, structure-aware design, forensic plan-reading, and maintenance. Let's recap the mechanisms.

## Recap & next steps  _(content, 3 min)_

To recap the mechanisms: index usage is a *cost* decision driven by selectivity and random-vs-sequential I/O; B-Tree order dictates leftmost-prefix rules and enables index-only scans via covering columns; plan-reading is really estimate-vs-actual forensics plus buffers; and most 'index problems' are really bloat, non-sargable predicates, or bad statistics. Next time: partial and covering strategies in depth, BRIN for correlated columns, GIN for jsonb/full-text, and extended statistics for correlated predicates. Bring a plan where estimated and actual rows diverge — those are the fun ones.
