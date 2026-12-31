# API reference

Made from the code with `python -m tools.api_doc`. Every path starts with `/api/v1`. Try them at [localhost:8080/api/docs](http://localhost:8080/api/docs) while the project is running.

Errors use the matching HTTP code and `{"detail": "reason"}`: 401 not logged in, 403 not allowed, 404 not found, 409 not possible now, 422 bad input, 429 too many tries, 503 main database down.

## Login

| Method | Path | Who | What it does |
|---|---|---|---|
| POST | `/auth/login` | Open | Login |
| POST | `/auth/refresh` | Open | Refresh |
| POST | `/auth/logout` | Open | Logout |
| GET | `/auth/me` | Anyone logged in | Me |
| POST | `/auth/worker/code` | Open | Worker code |
| POST | `/auth/worker/login` | Open | Worker login |

## Dashboard, map and analytics

| Method | Path | Who | What it does |
|---|---|---|---|
| GET | `/zones` | Admin, visitor | Zones |
| GET | `/zones/{pincode}` | Admin, visitor | Zone |
| GET | `/events` | Admin, visitor | Events |
| GET | `/dashboard` | Admin, visitor | Dashboard |
| GET | `/analytics` | Admin, visitor | Analytics |
| GET | `/fraud` | Admin, visitor | Fraud |
| GET | `/search` | Admin, visitor | Search |
| GET | `/notifications` | Admin, visitor | The latest things an admin may need to know, taken from the records. |
| GET | `/activity` | Admin | Activity |

## Workers, claims, payouts and settings

| Method | Path | Who | What it does |
|---|---|---|---|
| GET | `/workers` | Admin, visitor | List workers |
| GET | `/workers/{worker_id}` | Admin, visitor | Get worker |
| POST | `/workers/{worker_id}/release` | Admin | Release worker |
| GET | `/claims` | Admin, visitor | List claims |
| POST | `/claims/{claim_id}/review` | Admin | Review claim |
| GET | `/appeals` | Admin, visitor | List appeals |
| POST | `/appeals/{appeal_id}` | Admin | Decide appeal |
| GET | `/phone-changes` | Admin, visitor | Phone changes |
| POST | `/phone-changes/{change_id}` | Admin | Decide phone change |
| GET | `/payouts` | Admin, visitor | List payouts |
| GET | `/payouts/{payout_id}` | Admin, visitor | Get payout |
| POST | `/payouts/{payout_id}/retry` | Admin | Retry payout |
| GET | `/settings` | Admin, visitor | Read settings |
| PUT | `/settings` | Admin | Save settings |
| GET | `/calendar` | Admin, visitor | Read calendar |
| POST | `/calendar` | Admin | Add calendar |
| DELETE | `/calendar/{event_id}` | Admin | Remove calendar |
| GET | `/jobs/dead` | Admin, visitor | Dead jobs |
| POST | `/jobs/{job_id}/retry` | Admin | Retry job |

## Chat simulator

| Method | Path | Who | What it does |
|---|---|---|---|
| GET | `/chat/contacts` | Admin, visitor | Contacts |
| GET | `/chat/{phone}/messages` | Admin, visitor | Messages |
| GET | `/chat/{phone}/cards/{message_id}` | Admin, visitor | Card |
| POST | `/chat/inbound` | Admin, visitor | Inbound |
| PUT | `/chat/{phone}/offline` | Admin, visitor | Set offline |

## Demo

| Method | Path | Who | What it does |
|---|---|---|---|
| POST | `/demo/storm` | Admin, visitor | Start storm |
| GET | `/demo/storm/{run_id}` | Admin, visitor | Storm progress |
| POST | `/demo/skip-wait` | Admin, visitor | Skip wait |
| POST | `/demo/reset` | Admin | Replace everything with fresh demo data. |

## Worker's own pages

| Method | Path | Who | What it does |
|---|---|---|---|
| GET | `/me/profile` | Worker or private link | Profile |
| GET | `/me/status` | Worker or private link | Status |
| GET | `/me/history` | Worker or private link | History |
| GET | `/me/messages` | Worker or private link | Inbox |
| POST | `/me/location` | Worker or private link | Location |
| POST | `/me/start` | Worker or private link | Start |
| POST | `/me/stop` | Worker or private link | Stop |

## System

| Method | Path | Who | What it does |
|---|---|---|---|
| GET | `/alive` | Open | This process is running. The front door uses it, so pages still open when a database is down. |
| GET | `/health` | Open | Health |
| GET | `/health/detail` | Admin, visitor | Health detail |
| GET | `/monitoring` | Admin, visitor | Payout speed, queues, errors, and what needs attention. |
| POST | `/live/ticket` | Admin, visitor | The browser can't send a login header on a live stream, so it swaps its login for a one-time ticket. |
| GET | `/live` | One-time ticket | Live |
| POST | `/webhooks/payments` | Signed by the gateway | Payment webhook |
