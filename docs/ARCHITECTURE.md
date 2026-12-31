# Architecture

```mermaid
flowchart LR
  B[Browser] --> C[Caddy: website and load balancer]
  C --> A1[API 1] & A2[API 2]
  A1 & A2 --> M[(MySQL main)]
  A1 & A2 --> R[(Redis)]
  A1 & A2 -. if main is down .-> S[(MySQL standby)]
  M == GTID replication ==> S
  SCH[Scheduler, plus a spare] --> M
  M -- outbox --> R -- streams --> W[Worker 1 and 2]
  W --> M
  W --> G[Payment gateway: mock or Razorpay test]
  W --> CH[Chat: simulator, Telegram or text message]
  W --> X[Open-Meteo, NDMA, The Hindu]
```

The backend is one codebase that runs as three kinds of process, so a slow weather site can't freeze the website. MySQL is the only record of truth. Redis holds copies and queues that can be rebuilt from MySQL.

## From storm to payout

1. **Detect.** The scheduler queues a check of every area each five minutes. A worker fetches the signals and scores the area from 0 to 100. At 65 or more an event opens. It closes after two low checks in a row, and counts as ending at the first.
2. **Claim.** Each worker in that area, on shift, with cover, gets one claim. MySQL refuses a second one through a unique key.
3. **Assess.** When the event ends, or the day does, the lost working time is worked out and the fraud check runs.
4. **Pay.** The payout and its job are saved in one transaction. A worker process sends it with a fixed key, so a repeat can't pay twice.
5. **Tell.** The message is a separate job, so a failed message never affects a payment.

## Rules

- `loss = usual daily earnings × lost time ÷ shift length × model multiplier`
- `claim = the smaller of loss and plan % × usual daily earnings`
- A worker can't receive more than one day's usual earnings in a day.
- Usual earnings are the median of the last four weeks without festival weeks. New workers start on the city average.
- New cover starts after 24 hours. Late renewal has 12 hours' grace. A worker can't have two disruption claims within four hours.
- If all weather data is missing for over 30 minutes, an outage event pays half, with no multiplier.
- Events known in advance (matches, announced strikes) aren't covered. Weather always is.
- A claim in review gets half at once. An admin has 48 hours to decide; after that the rest is paid automatically.
- A failed UPI payment is tried three times, 40 minutes apart, then held 48 hours for a corrected UPI ID.

**Two things pay without the other signals:** with the city weights the team chose, one extreme signal can't reach 65. So very heavy rain (over 50 mm in an hour, or 115.6 mm in 24 hours) lifts the score to the level that pays, and an official NDMA alert rated Extreme sets it to 95. After a very wet day, cover lasts until the 24-hour total falls again.

**A known limit:** free weather data misses most city cloudbursts. [Three years of real weather](test-results/weather-replay.md) show how many; rain gauge readings would be needed to fix it.

**What the fraud check looks at**

| Sign | Result |
|---|---|
| One reading that jumped too far, two accounts on one phone or one UPI ID, most readings outside the area, too few readings | Half now, and a person looks |
| Two or more jumps, three accounts on one phone or one UPI ID, three readings marked fake | Refused, with the reason and an appeal |
| The model finds the pattern unusual | On its own, only a review. Together with a sign above, it can refuse |

Only a live location counts in Telegram: a pin can be dropped anywhere, and a forwarded one is somebody else's.
**A known limit:** neither browsers nor Telegram say whether a fake-location app is running. The field exists for a future phone app; until then such an app is caught only by jumps, the wrong area or shared accounts.

## When something fails

| What fails | What happens |
|---|---|
| Weather or air quality source | Second source if a key is set, then the last good reading for 30 minutes (marked old), then "missing". Never a made-up value. Impossible or hours-old readings count as missing |
| The government alert site | An alert it already gave stands until its own end time. A page we can't read is reported as "not checked", never as "no alert" |
| Our own internet | Seen as our problem, not a weather outage, so it pays nobody. A Wi-Fi login page in place of every site counts as this too |
| Redis, off or full | Reads and jobs use MySQL; live updates become a 15-second refresh. Logins, login codes and chat steps are never kept in Redis, so nothing old can come back with it |
| A Telegram message the bot can't handle | It is logged and left behind; everyone else is answered |
| Main MySQL | Pages read the standby and say so; changes get a clear 503; nothing is paid |
| A worker process | Its unfinished jobs are taken over by another |
| A job, five times | It moves to the failed list in Settings, where an admin can retry it |
| Payment gateway doesn't answer | The payment is looked up by its key before anything is sent again |
| A model file | Fixed rules are used instead |
| An API process | Caddy sends requests to the other one |
| The scheduler in charge | The spare takes the lock and continues |
| A chat message | A text message is sent instead (simulated) |
| The whole server | The website shows a recorded run |

**How we find out.** `services/monitor.py` turns the queues, heartbeats, payouts and errors into a short list of problems. The System page shows it, and serious ones also ring the bell. Unexpected errors are counted in `error_log`, one row for each kind, place and hour, without their messages, because those could hold personal details.

**A known limit:** somebody has to be looking at the website. Nothing sends a message to an admin's phone yet, and if the whole server is off, only a check from outside could notice.

## Security

- Admin passwords use bcrypt. Access tokens last 15 minutes, and logging out ends the session at once.
- Workers log in with a six-digit code: two minutes, five tries, used once. Only a hash is saved.
- Workers can read only their own records. Lists and the visitor account see masked phone numbers and UPI IDs.
- ID numbers are masked before anything is saved.
- All SQL values are bound parameters. Payment webhooks must be signed, and a repeat is ignored.
- Secrets exist only in `.env`, which Git ignores. Database and Redis ports open only on this computer.

## Where things are

| Folder | What is in it |
|---|---|
| `backend/api/` | Web routes and access checks |
| `backend/services/` | The business rules: scoring, events, claims, fraud, payouts, chat |
| `backend/db/` | Tables, migrations, demo data, transactions |
| `backend/queueing/` | Outbox, Redis Streams, scheduler lock |
| `backend/channels/`, `backend/payments/` | Swappable chat and payment connections |
| `backend/ml/` | One feature builder shared by training and live use, the models and their scores |
| `frontend/src/` | The website |
| `scripts/` | Setup, tests, backup, restore and hosting |

A backup is saved to `backups/` every hour and the newest 24 are kept. Restore one with `scripts/restore.sh`.

## The chat's design

`services/chat/views.py` decides what a message looks like once: title, progress, timeline, buttons and picture. Telegram and the website's simulator both draw that same view. Phones linked to Telegram use Telegram; every other phone uses the simulator.

- **One message for the form.** Sign-up edits a single message, so the chat stays short and no ID number is left in it. Receipts are separate and never edited.
- **Pictures** are drawn by `cards.py` in about 40 ms and 60 KB, in all five scripts.
- **One speed limit for all workers.** They share a counter in Redis, five messages per fifth of a second, because Telegram allows about 30 a second. If Telegram asks for a longer wait, the message goes back in the queue instead of holding a job past its 60-second lock.
- **Names** taken from Telegram appear only on that person's own card. The dashboard shows "Worker 1234".
