# Class script — Indexing in PostgreSQL

*Audience 80% beginner / 20% advanced · 90 min · content/code 60/40 · brief: `indexing_beginner`*

**Faithfulness self-check:** PASS

## Opening & framing  _(content, 4 min)_

Quick show of hands: who's watched a query sit there spinning for ten seconds on a table you *know* isn't that big? Keep that feeling in mind. Today we're going to fix exactly that. By the end of this session you'll be able to look at a slow query, add the right index, and — importantly — *prove* it got faster. No magic, just a clear mental model and one tool (`EXPLAIN`) we'll lean on the whole way through.

## Why indexes matter  _(code, 18 min)_

Let's start with a picture. Imagine a 900-page textbook with **no index** at the back. To find every mention of the word 'deadlock', you'd have to read all 900 pages, one by one. That's what a database calls a **sequential scan** — it reads every single row to answer your question. Fine for a tiny table, painful for a big one.

An **index** is that missing back-of-the-book index: a separate, sorted structure that points straight to the rows you want, so the database can jump there instead of reading everything. Let's see the slow version first so we have something to beat.

```sql
-- A table with a million rows and NO index on email
CREATE TABLE users (id bigserial PRIMARY KEY, email text, name text);

-- Ask PostgreSQL how it will run this query (it doesn't run it yet):
EXPLAIN SELECT * FROM users WHERE email = 'ada@example.com';

-- Output (the important line):
--   Seq Scan on users  (cost=0.00..18334.00 rows=1 ...)
--   ^ 'Seq Scan' = it will read every row. That's what we want to avoid.
```
- Create a table with no index yet
- Run EXPLAIN (a dry run — it shows the plan without executing)
- Spot the words 'Seq Scan' — that's the slow path we'll fix next

> **Checkpoint (question):** In your own words, why is a sequential scan slow on a large table?
>
> _Expected:_ Because it reads every row to find matches, so the work grows with the size of the whole table, not the number of matches.

_Why this: Beginners need the concrete book analogy before the term 'sequential scan'; seeing the slow plan first makes the fix feel earned._

→ We've seen the slow path and named it. Now let's build the shortcut that turns that 'Seq Scan' into something much faster.

## B-Tree indexes  _(code, 18 min)_

PostgreSQL's default index is a **B-Tree**. Don't let the name scare you — think of it as a phone book: entries kept in **sorted** order so you can flip straight to the 'M's instead of reading from 'A'. Because it's sorted, a B-Tree helps with equality (`=`), ranges (`<`, `>`, `BETWEEN`), and prefix matches like `LIKE 'ada%'`. It does *not* help with `LIKE '%ada'`, because you can't flip to a *suffix* in a phone book. Let's add one and watch the plan change.

```sql
-- Create a B-Tree index on the column we filter by
CREATE INDEX idx_users_email ON users(email);

-- Same query as before — ask for the plan again:
EXPLAIN SELECT * FROM users WHERE email = 'ada@example.com';

-- Output now:
--   Index Scan using idx_users_email on users  (cost=0.42..8.44 rows=1 ...)
--   ^ 'Index Scan' + a much smaller cost. Same query, tiny effort.
```
- Create the index with CREATE INDEX
- Re-run EXPLAIN on the identical query
- Watch 'Seq Scan' become 'Index Scan' and the cost drop sharply

> **Checkpoint (question):** Why would an index on `email` help `WHERE email = 'x'` but not `WHERE email LIKE '%example.com'`?
>
> _Expected:_ The index is sorted by the start of the value, so it can jump to a known prefix; a leading wildcard has no known start, so it can't be looked up in sorted order.

_Why this: The phone-book framing keeps B-Trees intuitive; showing which operators it helps prevents the common beginner myth that indexes speed up everything._

→ We can see the plan changed — but I don't want you to take my word (or the word 'Index Scan') on faith. Let's learn to read these plans properly.

## Reading EXPLAIN plans  _(content, 24 min)_

`EXPLAIN` shows the plan; `EXPLAIN ANALYZE` actually runs the query and shows what really happened. Let's read one together, left to right:

```
Index Scan using idx_users_email on users
  (cost=0.42..8.44 rows=1 width=64)
  (actual time=0.031..0.033 rows=1 loops=1)
```

Three things to look at. **The node type** ('Index Scan' — good; 'Seq Scan' on a big table — a red flag). **cost** is PostgreSQL's *estimate* in arbitrary units (startup..total); lower is cheaper. **rows** appears twice — the *estimated* rows and, with ANALYZE, the *actual* rows. When those two numbers are wildly different, PostgreSQL is guessing badly, usually because its statistics are stale — the fix is a quick `ANALYZE users;`. That estimate-vs-actual gap is the single most useful thing on the whole page.

> **Checkpoint (exercise):** You run EXPLAIN ANALYZE and see `rows=1` estimated but `rows=50000` actual. What's likely wrong, and what's the one-line fix?
>
> _Expected:_ The planner's statistics are stale, so its estimate is way off; run `ANALYZE users;` (or `VACUUM ANALYZE`) to refresh them.

_Why this: Reading a real plan line-by-line is the highest-leverage skill; kept it purely explanatory (no live coding) to match the content-heavy budget for this slot._

→ Now you can prove whether an index is helping. Let's use that skill to avoid the mistakes that quietly make indexes useless.

## Common indexing pitfalls  _(content, 23 min)_

Three traps catch almost everyone. **One: low-variety columns.** An index on a boolean `is_active` barely helps — half the table matches, so the planner often ignores the index and scans anyway. Indexes shine when a query returns a *small slice*. **Two: wrapping the column in a function.** `WHERE lower(email) = 'ada@x.com'` can't use a plain index on `email`, because the index stores `email`, not `lower(email)`. The fix is an **expression index**: `CREATE INDEX ON users (lower(email));`. **Three: over-indexing.** Every index must be updated on each INSERT/UPDATE, so ten indexes on a write-heavy table make writes crawl. The rule of thumb: index for the queries you actually run, then confirm with `EXPLAIN` — never index 'just in case'.

> **Checkpoint (question):** Your index on `email` isn't used by `WHERE lower(email) = '...'`. Why, and what's the fix?
>
> _Expected:_ The index stores raw `email`, but the query asks for `lower(email)`; create an expression index on `lower(email)` so the stored value matches the predicate.

_Why this: Naming the three traps with a one-line fix each is what a reviewer can carry back to real code; the function-wrapping trap is the most common in practice._

→ That's the toolkit: add indexes deliberately, avoid the traps, and always verify. Let's pull it together.

## Recap & next steps  _(content, 3 min)_

So here's the whole story in one breath: an index is a sorted shortcut, the B-Tree is PostgreSQL's default, `EXPLAIN` is how you *prove* it's being used, and the classic traps are low-variety columns, wrapping the column in a function, and over-indexing a write-heavy table. Next session we go one level up: composite indexes (indexing two columns together) and partial indexes. Bring a slow query from your own project — we'll speed it up live.
