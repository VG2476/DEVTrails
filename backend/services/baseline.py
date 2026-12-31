"""What a worker normally earns in a day."""
from datetime import date

import db
from services import app_settings, rules

_MEDIAN = """
WITH days AS (
  SELECT wd.earnings
  FROM work_days wd
  WHERE wd.worker_id = :w AND wd.work_date >= :day - INTERVAL 28 DAY AND wd.work_date < :day
    AND (:all_weeks OR NOT EXISTS (
      SELECT 1 FROM calendar_events f
      WHERE f.kind = 'festival' AND f.city IN ('*', :city)
        AND YEARWEEK(wd.work_date, 3) BETWEEN YEARWEEK(f.start_date, 3) AND YEARWEEK(f.end_date, 3)))
), ranked AS (
  SELECT earnings, ROW_NUMBER() OVER (ORDER BY earnings) AS position, COUNT(*) OVER () AS total FROM days
)
SELECT AVG(earnings) AS median FROM ranked WHERE position IN (FLOOR((total + 1) / 2), CEIL((total + 1) / 2))
"""


async def for_worker(worker_id: str, day: date) -> float:
    """Median of four weeks without festival weeks, blended with the city average for new workers."""
    w = await db.one("SELECT v.city, w.created_at FROM workers w JOIN v_worker_summary v ON v.id = w.id WHERE w.id = :w", w=worker_id)
    own = None
    for all_weeks in (False, True):  # if every week had a festival, use them all
        own = await db.scalar(_MEDIAN, w=worker_id, day=day, city=w["city"], all_weeks=all_weeks)
        if own is not None:
            break
    averages = await app_settings.get("city_baseline")
    weeks = max(0, (day - w["created_at"].date()).days // 7)
    return rules.blend_baseline(own, averages.get(w["city"], 900), weeks)
