# Phase 5 Learning Guide: Period Tracking, Cycle Calculations & Calendar

## What Was Built

- **Pure Calculation Module (`backend/app/services/cycle_service.py`):** Implemented all Section 7 rules in pure, side-effect-free functions (`get_user_today`, `validate_period_dates`, `calculate_cycle_stats`, `calculate_prediction`, `build_calendar_month`).
- **Period & Calendar APIs (`backend/app/routes/periods.py`, `calendar.py`, `dashboard.py`):** Added `GET/POST /periods`, `PUT/DELETE /periods/{id}`, `GET /periods/stats`, `GET /periods/prediction`, `GET /calendar?month=YYYY-MM`, and wired real cycle stats into `GET /dashboard`.
- **Frontend Tracker, Calendar & Chart (`frontend/src/`):** Built `Periods.jsx` (log, finish ongoing, edit, delete with confirmation), `CalendarPage.jsx` + `MonthCalendar.jsx` (month navigation, legend, three statuses), `CycleChart.jsx` (Chart.js bar chart with text summary), and updated `Dashboard.jsx`.

## Worked Calculation Example

Suppose a user has recorded 4 period start dates:
- `2026-01-01`, `2026-01-29` (28 days), `2026-02-28` (30 days), `2026-03-27` (27 days).
1. **Cycle lengths:** `[28, 30, 27]` (all between 15 and 60 days, so none are outliers).
2. **Average:** `(28 + 30 + 27) / 3 = 28.33` → rounded to **28 days**.
3. **Predicted next start:** `2026-03-27 + 28 days = 2026-04-24`.
4. **Estimated window:** shortest = 27 (`2026-04-23`), longest = 30 (`2026-04-26`).
5. **Confidence:** 3 valid lengths and `30 - 27 = 3 <= 7`, so standard confidence.

## 5 Viva Questions & Answers

1. **Why is `cycle_service.py` written as pure functions without database queries?**
   *Answer:* Pure functions take plain inputs (`PeriodEntry` lists and `today: date`) and return deterministic dictionaries, making them fast and easy to unit-test across edge cases like leap years, timezones, and irregular cycles.

2. **Why does the system exclude cycle lengths under 15 or over 60 days from the average?**
   *Answer:* Extremely short or long gaps usually indicate a missed log entry or unusual event; excluding them prevents skewing the average while flagging them to the user.

3. **Why must we never assume a 28-day cycle when a user has fewer than 2 periods?**
   *Answer:* Many people do not have 28-day cycles. Returning `"Not enough data yet"` avoids giving misleading estimates.

4. **How does `get_user_today` handle users near midnight in different timezones?**
   *Answer:* It converts the current UTC timestamp into the user's configured IANA timezone (`UserPreference.timezone`) using Python's `zoneinfo.ZoneInfo` before extracting `.date()`.

5. **Why are all cycle calculations performed on the server instead of the browser?**
   *Answer:* Keeping calculations on the server ensures consistent timezone/date rules across APIs (`dashboard`, `periods/prediction`, `calendar`) and prevents client-side drift.
