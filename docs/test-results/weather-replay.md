# Three years of real weather, replayed

Made by `scripts/backtest.sh`. It puts the hourly rain, temperature and air quality of 20 areas from 01 Jan 2023 to 31 Dec 2025 through the same scoring and payout code that runs live.

- **Score alone:** the weighted score must reach 65. This was the rule until this replay was made.
- **Any one extreme signal:** also pays when rain passes 50 mm an hour, heat passes 42 °C or the US air quality index passes 300.
- **Score or very heavy rain:** the rule the app uses now. It also pays when rain passes 50 mm an hour, or 115.6 mm in 24 hours, the weather department's own line for "very heavy".

## Would it have paid on known bad days?

The days were chosen from news reports before the first run. Caught in at least one area: Score alone 0 of 12, Any one extreme signal 0 of 12, Score or very heavy rain (live) 3 of 12.

| City | Day | What happened | Most rain in an hour* | Most rain in 24 hours* | Worst air* | Score alone | Any one extreme signal | Score or very heavy rain (live) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bengaluru | 22 Oct 2024 | [Yelahanka flooded, 190 mm](https://www.deccanherald.com/amp/story/india%2Fkarnataka%2Fbengaluru%2Fintense-rainfall-cripples-bengaluru-hundreds-evacuated-3244157) | 8 mm | 31 mm | 101 | missed | missed | missed |
| Bengaluru | 19 May 2025 | [Up to 132 mm overnight](https://www.business-standard.com/india-news/bengaluru-under-water-again-as-heavy-rainfall-batters-city-125051901363_1.html) | 8 mm | 23 mm | 72 | missed | missed | missed |
| Chennai | 04 Dec 2023 | [Cyclone Michaung, airport closed](https://en.wikipedia.org/wiki/Cyclone_Michaung) | 28 mm | 257 mm | 60 | missed | missed | 5 of 5 |
| Chennai | 15 Oct 2024 | [Schools and offices closed](https://thenewsminute.com/tamil-nadu/live-blog-chennai-rains-intensify-meenambakkam-records-50-mm-of-rainfall) | 13 mm | 75 mm | 50 | missed | missed | missed |
| Chennai | 30 Nov 2024 | [Cyclone Fengal](https://watchers.news/2024/12/01/record-rains-and-3-dead-as-cyclone-fengal-makes-landfall-over-puducherry-india/) | 33 mm | 173 mm | 55 | missed | missed | 5 of 5 |
| Delhi | 09 Jul 2023 | [153 mm in a day](https://www.business-standard.com/india-news/delhi-records-highest-single-day-rainfall-for-july-since-1982-imd-123070900107_1.html) | 10 mm | 51 mm | 68 | missed | missed | missed |
| Delhi | 28 Jun 2024 | [228 mm in a day](https://scroll.in/latest/1069909/delhi-sees-highest-single-day-june-rainfall-in-88-years) | 5 mm | 29 mm | 158 | missed | missed | missed |
| Delhi | 18 Nov 2024 | [Smog, official AQI 494](https://www.deccanherald.com/amp/story/india/delhi/delhi-pollution-physical-classes-for-10th-12th-students-suspended-3281706) | 0 mm | 0 mm | 220 | missed | missed | missed |
| Mumbai | 08 Jul 2024 | [300 mm in six hours](https://www.geo.tv/latest/553192-heavy-monsoon-300mm-rain-paralyses-life-in-mumbai) | 5 mm | 26 mm | 83 | missed | missed | missed |
| Mumbai | 25 Sep 2024 | [250 mm in six hours](https://watchers.news/2024/09/28/mumbai-sees-its-wettest-september-day-in-3-years-after-250-mm-9-8-inches-of-rain-hit-the-city-in-6-hours-india/) | 13 mm | 50 mm | 76 | missed | missed | missed |
| Mumbai | 26 May 2025 | [295 mm in Colaba](https://www.newsbytesapp.com/news/india/mumbai-breaks-107-year-record-for-may-rainfall/story) | 18 mm | 62 mm | 94 | missed | missed | missed |
| Mumbai | 19 Aug 2025 | [151 mm in six hours](https://www.freepressjournal.in/amp/mumbai/mumbai-lashed-by-heavy-rains-santacruz-records-151-mm-in-6-hours) | 16 mm | 175 mm | 55 | missed | missed | 5 of 5 |

\* In the past-weather data, not at a weather station.

## Days a year with a payout, in an average area

| City | Score alone | Any one extreme signal | Score or very heavy rain (live) |
| --- | --- | --- | --- |
| Bengaluru | 0.0 | 0.0 | 0.0 |
| Chennai | 0.0 | 0.2 | 1.9 |
| Delhi | 5.3 | 48.4 | 5.9 |
| Mumbai | 0.0 | 1.0 | 2.4 |

## Average weekly payout to one worker, and its share of the price

Over 100% means the price doesn't cover the payouts.

| City | Plan | Score alone | Any one extreme signal | Score or very heavy rain (live) |
| --- | --- | --- | --- | --- |
| Bengaluru | Basic, ₹69 | ₹0 (0%) | ₹0 (0%) | ₹0 (0%) |
| Bengaluru | Plus, ₹89 | ₹0 (0%) | ₹0 (0%) | ₹0 (0%) |
| Bengaluru | Pro, ₹99 | ₹0 (0%) | ₹0 (0%) | ₹0 (0%) |
| Chennai | Basic, ₹69 | ₹0 (0%) | ₹0 (1%) | ₹10 (15%) |
| Chennai | Plus, ₹89 | ₹0 (0%) | ₹0 (1%) | ₹12 (14%) |
| Chennai | Pro, ₹99 | ₹0 (0%) | ₹0 (1%) | ₹15 (16%) |
| Delhi | Basic, ₹69 | ₹25 (36%) | ₹308 (447%) | ₹27 (40%) |
| Delhi | Plus, ₹89 | ₹29 (33%) | ₹377 (424%) | ₹32 (36%) |
| Delhi | Pro, ₹99 | ₹34 (35%) | ₹507 (512%) | ₹38 (39%) |
| Mumbai | Basic, ₹69 | ₹0 (0%) | ₹5 (8%) | ₹10 (15%) |
| Mumbai | Plus, ₹89 | ₹0 (0%) | ₹6 (7%) | ₹12 (14%) |
| Mumbai | Pro, ₹99 | ₹0 (0%) | ₹8 (8%) | ₹16 (16%) |

## What this can't show

- The past weather is a computer estimate averaged over several kilometres and a whole hour, not a rain gauge. It misses most city cloudbursts: 300 mm in Mumbai on 8 July 2024 appears as 26 mm. On the 11 rain days above, the live source's own saved forecasts gave the same rain as this data, so the live system has the same blind spot. No scoring rule can fix that; readings from rain gauges could.
- News, strikes and official alerts have no archive here, so they count as calm. Live, an official alert rated Extreme pays by itself.
- It assumes honest workers on average earnings who are always covered, full price paid, an equal mix of the four shifts, and that all work stops during an event.
- Costs of running the business are not included.
