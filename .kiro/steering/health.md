---
inclusion: always
---
# Health plan - how to work in this repo

**This repo is public.** Never put weight, BP, lab values, daily food totals, or medical
details in it. Those go in `Health Tracker.xlsx` (OneDrive `Personal/Health/`), using
`.venv/bin/python tools/log.py ...`. The old private repo `~/projects/health` is an archive.

## Source of truth
- `plan.md`: schedule, 12-7 PM eating window, Tuesday ~22-hr fast (skip Meal 1, break at
  dinner), targets (1,600-1,900 cal, 140g+ protein, 30g+ fiber, under 13g sat fat).
- `weeks/YYYY-MM-DD.md`: the week. Keep the `## Day by day` table with columns
  Day | Meal 1 | Dinner | Snack | Move, and days written like `Mon 11/30`. `build.py` reads it.
  Put "FAST" in Meal 1 on fast days, "strength" in Move on strength days,
  "Eating out" / "Date night" in Dinner.
- `workouts/plan.md`: program. `build.py` pulls the `## The session` section into strength days.
- `groceries/YYYY-MM-DD.md`: `- [ ]` items become checkboxes on the page.

## Weekly rhythm
- Thursday: weigh-in (morning, before coffee/food) and eating-out night.
- Tuesday: fast day; that night build the grocery list and ask what the wife is cooking.
- Wednesday morning: groceries.
- Friday (sometimes Saturday): date night.
- Wife cooks many dinners; plan Meal 1 and the snack clean so dinner has room.

## Nutrition numbers
Estimates are from typical values. When James gives a label number, use it and update the file.

## After any change
Run `.venv/bin/python build.py`, then commit `index.html` with the markdown changes and push.
