<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner-light.svg" width="100%" alt="GigKavach: Bad weather shouldn’t cost a day’s pay.">
</picture>

<br><br>

<a href="https://github.com/Sumukh-2006/GigKavach/actions/workflows/tests.yml"><img src="https://github.com/Sumukh-2006/GigKavach/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests"></a>
<img src="https://img.shields.io/badge/React_19-0b7ea4?style=flat-square&logo=react&logoColor=white" alt="React 19">
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/XGBoost-ff6b35?style=flat-square" alt="XGBoost">
<img src="https://img.shields.io/badge/MySQL_8.4-00618a?style=flat-square&logo=mysql&logoColor=white" alt="MySQL 8.4">
<img src="https://img.shields.io/badge/Redis_8-c6302b?style=flat-square&logo=redis&logoColor=white" alt="Redis 8">
<img src="https://img.shields.io/badge/Docker-1d63ed?style=flat-square&logo=docker&logoColor=white" alt="Docker">
<img src="https://img.shields.io/badge/Leaflet-199900?style=flat-square&logo=leaflet&logoColor=white" alt="Leaflet">

<br>

**[Open the live site](https://gigkavach-live.vercel.app)**

</div>

## Watch it in 96 seconds

https://github.com/user-attachments/assets/1aeb767f-e2c8-42ff-8e5e-04298d3ce00a

The recordings are of the real app. The storm that pays 13 riders plays at normal speed. The last part is the Telegram bot on a real phone, being paid for a pretend storm.

## What it does

When heavy rain, extreme heat, bad air or a curfew hits, delivery workers lose income and have no simple way to claim it back. GigKavach watches conditions area by area and starts a payout **automatically**. The worker never fills in a claim form.

<table>
  <tr>
    <td width="33%" valign="top"><h3>1. Detect</h3>A Disruption Composite Index (DCI) rates how bad conditions are in each pin code.</td>
    <td width="33%" valign="top"><h3>2. Check</h3>Rules and a model look for false locations, many accounts on one phone or UPI ID, and groups claiming together. If in doubt, a person decides.</td>
    <td width="33%" valign="top"><h3>3. Pay</h3>A model works out a fair amount from recent earnings, then sends it over UPI.</td>
  </tr>
</table>

## Try it now

Open [gigkavach-live.vercel.app](https://gigkavach-live.vercel.app). The website is always on. The server behind it runs only during demos, to save student credit:

- **Server on:** choose **Look around as a visitor**. No password needed.
- **Server off:** choose **Watch the recorded run**. You can still start a storm and see it pay.

Then choose **Start the tour**. It walks you through every main page in about a minute.

## How to use it

**1. Take the tour.** It is offered on your first visit. To see it again, choose **Take the tour** in the menu.

**2. Become a rider.** Open **Chat simulator**, choose **New worker**, then **Sign up in one click**, then **Skip the wait** (cover normally starts after 24 hours).

**3. Make it rain.** Open **Demo console**, keep Koramangala as the area and press **Start**. In about ten seconds the rider is paid, and the same amount shows in the chat and on the dashboard.

**4. Look around.**

| Page | Use it to |
|---|---|
| Dashboard | See every rider as a building, what was paid today and what needs a person |
| Heatmap | See the score of each area and what is causing it |
| Claims & fraud | Approve or block doubtful claims, and answer appeals |
| Payouts | Open any payment to see its receipt and each step it took |
| Analytics | Compare what riders pay with what is paid out |
| Workers | Find a rider and see their cover, claims and payments |
| Settings | See the plans and the calendar, change the rules and retry failed jobs |

**5. See the rider's side.** Riders use only the chat. They can also open `/worker` on the same address, type their phone number, and sign in with the code sent to their chat.

Visitors can look at everything and start storms. Only the admin can decide claims and change settings.

Press `Ctrl K` (`⌘ K` on a Mac) on any page to find a rider, an area, a payment or a page.

## The story page

The home page tells one rainy afternoon as you scroll: rain becomes words, then a score, then a rider's day, then a payment. It is about 13 KB of code with no 3D library, and it has plain versions for people who prefer less motion or whose browser has no WebGL.

The dashboard shows a 3D city with one building for each registered worker, coloured by the area's score. Rings spread, rain falls and dots move only when the server reports a check, a disruption or a payout. The 3D library loads on this page only, and browsers without WebGL get a list of areas instead.

On Analytics and the dashboard, money in and out is one chart to read by day or week, zoom, switch between area and bars, or open in full. On Payouts, every square is one real payout, and opening it shows its receipt and each status change. Every list opens as a board, with a table one click away. The menu folds into a small dock, counts what is waiting for a person, and previews a page before you open it. With a mouse, the cursor shows what it can do: inspect, explore, view or drag. It is never used on touch screens or with reduced motion, and the command palette can switch it off.

<img src="docs/assets/preview-website.png" width="100%" alt="Eight moments from the story page, from a stormy night to a clear morning">

## Inside the app

<table>
  <tr>
    <td width="50%"><img src="docs/assets/screen-1.png" alt="Map of covered areas with scores"><br><b>Live map</b> scored every five minutes from real weather, air quality, news and government alerts</td>
    <td width="50%"><img src="docs/assets/screen-2.png" alt="Claims waiting for review"><br><b>Fraud checks</b> with plain reasons</td>
  </tr>
  <tr>
    <td><img src="docs/assets/screen-3.png" alt="Demo console after a storm"><br><b>Demo console</b>: start a storm and watch it pay</td>
    <td><img src="docs/assets/screen-4.png" alt="Chat simulator showing a payout message"><br><b>Chat simulator</b> in five languages, in place of WhatsApp</td>
  </tr>
</table>

<sub>Workers and payments shown are made-up demo data.</sub>

## Run it

You need [Docker](https://www.docker.com/products/docker-desktop/) and about 4 GB of free memory.

```bash
git clone https://github.com/Sumukh-2006/GigKavach.git
cd GigKavach
sh scripts/setup.sh        # Windows: powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

Open [localhost:8080](http://localhost:8080) and log in as `admin@gigkavach.local`. The script makes a random password and saves it as `ADMIN_PASSWORD` in `.env`.

Then follow [How to use it](#how-to-use-it).

## Connect Telegram

The built-in chat needs no setup. To talk to GigKavach from a real phone, connect your own Telegram bot. It is free and takes about five minutes.

1. In Telegram, open [@BotFather](https://t.me/BotFather) and send `/newbot`. Choose a name, then a username that ends in `bot`.
2. BotFather replies with a token. Treat it like a password: anyone who has it controls your bot.
3. Open the `.env` file in the project folder and change these two lines:

   ```
   CHAT_CHANNEL=telegram
   TELEGRAM_BOT_TOKEN=paste-your-token-here
   ```

4. Run `sh scripts/setup.sh` again. It keeps your data and passwords.
5. On your phone, open your bot, press **Start**, then **Share phone number**, and follow the sign-up. Use made-up ID and UPI details.
6. To see a payout straight away: sign in to the website as the admin, open **Chat simulator**, choose yourself and press **Skip the wait**. Then open **Demo console**, choose your area and press **Start**. The receipt arrives on your phone.

The bot's menu has your cover, your area's risk, your week, past payouts, shift hours and language. To count as working, start a shift and share your **live** location; a dropped pin does not count.

**If the bot doesn't answer:** check that Docker is running and that both lines in `.env` are saved, then look at `docker compose logs scheduler-1 scheduler-2 | grep -i telegram`. One bot can serve only one running copy of GigKavach, so stop any other copy that uses the same token. To go back to the built-in chat, set `CHAT_CHANNEL=simulator` and run the script again.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/flow-dark.svg">
  <img src="docs/assets/flow-light.svg" width="100%" alt="Weather and news feed a score engine, then ML models, then chat and UPI">
</picture>

It keeps working when parts of it fail. With Redis off it uses MySQL. With MySQL off, pages come from a standby copy. If a worker process dies, another finishes its payouts, and nobody is paid twice. The **System** page shows payout speed, queues and errors, and warns when a part stops. [The failure tests](docs/test-results/failure-test.txt) break each part on purpose to prove it, and a test of the whole system passes all 27 checks, including a full power cut.

| Measured on a MacBook, 30 Dec 2026 | Result | Target |
|---|---|---|
| Area scores from cache, 95th percentile | 18 ms | 50 ms |
| Dashboard with 20 users, 95th percentile | 47 ms | 300 ms |
| Chat reply delivered, 95th percentile | 206 ms | 1,000 ms |
| Bot reply, 40 people typing without pause, median | 1.6 s | Telegram allows 30 messages a second |
| Story page on a processor slowed 4 times | 60 frames a second | 40 |
| Payouts a minute, mock gateway, 1 / 2 / 4 workers | 14,061 / 24,406 / 34,230 | 500 |

**What is pretend:** payments use a mock bank, the chat is a simulator (Telegram is optional), and the models are trained on made-up data, so their scores don't show real-world accuracy. Delivery platforms share no public data, so live scores use four of the five signals.

**What real weather showed:** [three years of past weather](docs/test-results/weather-replay.md), replayed through the payout rules, first paid on none of 12 known bad days. One extreme signal couldn't trigger cover, so very heavy rain now does by itself, which catches 3. The other 9 don't show up in free weather data as rain or smog that strong; catching them needs rain gauges and local air sensors.

## Read more

- [Architecture](docs/ARCHITECTURE.md): the parts, the payout rules and what happens when each part fails
- [Viva notes](docs/VIVA.md): each DBMS and distributed systems idea, where it is in the code, and how to show it
- [API reference](docs/API.md) · [Hosting it](docs/HOSTING.md) · [Live demo manual](docs/DEMO.pdf) · [Test results](docs/test-results/)

### Tests

```bash
scripts/test-backend.sh                  # 425 tests on real MySQL and Redis
cd frontend && npm ci && npm test        # website tests
npm run e2e                              # 49 full journeys in Chrome; the project must be running. They start a demo storm
../scripts/test-buttons.sh               # presses every button that changes data and checks the database, on a separate copy
../scripts/test-system.sh                # everything together, then every part switched off while it works, on a separate copy (20 minutes)
python3 ../scripts/check-live.py         # is live data arriving, and is every score right? Only reads
python3 scripts/failure-test.py          # breaks things on purpose
scripts/load-test.sh                     # measures speed, then resets the demo data
scripts/backtest.sh                      # replays three years of real weather through the payout rules
scripts/stress-bot.sh                    # 60 people at once, on a stand-in for Telegram
cd frontend && npm run stress            # smoothness, memory and a crowd of 300
```

The browser journeys also pass on the public site. [Hosting it](docs/HOSTING.md) has the steps and the cost.

## Who built it

Started as a hackathon project by **Team Quadcore**.

| | |
|---|---|
| [**Sumukh Shandilya**](https://github.com/Sumukh-2006) | Backend and disruption score engine |
| **Varshit** | WhatsApp and API integration |
| **Vijeth** | Frontend and dashboard design |
| **V Saatwik** | ML models and fraud detection |
