# Viva notes

Each idea, where it is in the code, and how to show it. Start the project first with `sh scripts/setup.sh`.

To open MySQL: `docker compose exec mysql sh -c 'MYSQL_PWD=$MYSQL_PASSWORD mysql -u$MYSQL_USER $MYSQL_DATABASE'`

## Databases

| Idea | Where | How to show it |
|---|---|---|
| Normalised tables, foreign keys, CHECK | `backend/db/schema/` | `SHOW CREATE TABLE claims;` |
| UNIQUE as the last defence | `claims (worker_id, event_id, claim_date)`, `payouts (claim_id, part)` | Insert the same claim twice; MySQL refuses |
| Transactions (ACID) | `db.tx()` in `db/__init__.py` | A payout and its job are saved together or not at all |
| Isolation level and row locks | READ COMMITTED; `FOR UPDATE` in `services/claims.py` | Two claims can't both use one day's limit |
| Deadlock handling | `db.retrying()` | The loser of a deadlock (error 1213) is run again |
| Trigger | `audit_log` | Payouts page → History: status changes written by MySQL itself |
| Views | `v_worker_summary`, `v_daily_money` | `SELECT * FROM v_daily_money LIMIT 5;` |
| Window functions and CTEs | `_CREATE` in `services/claims.py`; median in `services/baseline.py` | One statement creates every claim for a storm |
| Indexes | [Query plans](test-results/query-plans.txt) | `EXPLAIN ANALYZE` the same queries |
| Replication | `scripts/standby-setup.sh` (GTID) | Dashboard → System health: "0 s behind" |
| Migrations | `db/migrate.py` | `SELECT * FROM schema_migrations;` |

**A good question to expect:** why does the payouts query scan the whole table when there is an index? The demo has only about 300 payouts and nearly all are "paid", so MySQL reckons a scan is cheaper. The rare statuses, such as `retrying`, do use the index.

## Distributed systems

| Idea | Where | How to show it |
|---|---|---|
| Cache-aside with expiry | `cache.cached()` | Open the dashboard twice within 15 seconds; the second read comes from Redis |
| Stopping a cache stampede | The lock and 10% random expiry in `cache.cached()` | One caller refills while the rest wait |
| Transactional outbox | `queueing/jobs.py` | A job can't be lost between MySQL and Redis |
| Message queue, consumer groups | Redis Streams in `queueing/streams.py` | Two workers share one queue |
| At-least-once delivery + idempotency | Unique job keys and gateway keys | Failure test 1: a killed worker, each claim still paid once |
| Dead-letter queue | `status = 'dead'` in `outbox` | Settings → Failed jobs |
| Leader election with a lease | `queueing/leader.py` | `docker compose kill scheduler-1`, then watch the other take over |
| Replication lag | `/monitoring` | The System page |
| Monitoring: speed, queue length, errors | `services/monitor.py` | Stop both workers, open System, and wait a minute |
| Horizontal scaling | `--scale worker-2=3` | [Load test](test-results/load-test.txt): 14,061 → 24,406 → 34,230 payouts a minute |
| Load balancing, health checks | `frontend/Caddyfile` | Kill `api-1`; the site keeps answering |
| Circuit breaker | `services/signals.py`, `cache.py` | After three failures a source is skipped for a minute |
| Graceful degradation | [Failure table](ARCHITECTURE.md#when-something-fails) | `docker compose stop redis`, then start a storm |
| CAP in practice | MySQL down: reads stay available, writes stop | Money needs consistency, so we refuse writes instead of risking two versions |
| Publish/subscribe | `cache.publish()` → `/live` | Open two browser windows and start a storm in one |
| Rate limiting | `cache.hit_limit()` | 11 wrong logins in a minute give error 429 |

**Why doesn't doubling the workers double the speed?** They share one MySQL, and each payout writes to disk several times. That shared part becomes the limit (Amdahl's law).

**Why is Redis not the source of truth?** It saves to disk once a second, so a crash can lose the last second. The opposite also happened in testing: a login ended while Redis was off worked again when Redis returned with its old copy. So logins and chat steps are read from MySQL only. Every job is also in MySQL's outbox and is put back if it goes missing.

## Machine learning

- One function builds the features for training and live use (`ml/features.py`), and a test checks that both match.
- Trained on made-up data. The test scores show the pipeline works, not real-world accuracy.
- Rules run beside the fraud model. Neither missing location data nor the model alone ever blocks anyone.
- The Claims & fraud page compares live scores with training and warns if they drift.

## A five-minute demo

1. Dashboard: real numbers, live weather, system health.
2. Chat simulator → New worker → Sign up in one click → Skip the wait.
3. Demo console → Start. Watch the six steps.
4. Back to the chat: the payout message. Payouts page: the same amount, with its history.
5. Claims & fraud: a claim in review with its reason. Approve it, and the second half is paid.
6. `docker compose stop redis`, start another storm in a different area, and it still pays. Then `docker compose start redis`.

## Distributed rate limiting

Two worker programs send to one Telegram bot, so a limit inside each program would add up to double. `_take_turn` in `backend/channels/telegram.py` counts sends in Redis with `INCR` on a key named after the current fifth of a second. `INCR` is atomic, so two workers can't both take the last place. Counting whole seconds wasn't enough: 25 messages at the end of one second and 25 at the start of the next is 50 within one second. To show it, run `scripts/stress-bot.sh`; "told to wait" fell from 710 to under 10.
