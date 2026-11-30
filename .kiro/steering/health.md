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
- `groceries/YYYY-MM-DD.md`: this week's list (top of the Groceries page), grouped by what
  it's for (batch A, batch B, snacks, restock). `groceries/staples.md`: everything we use,
  by store section (bottom of the page). Add new recipe ingredients to staples. `- [ ]`
  items become checkboxes.
- `## Day by day` may have a 6th column, Prep (shown as a checklist item on Today).
- `recipes/{lunch,snack,dinner}/name.md`: one recipe per file, same layout every time:
  `# Title`, then `<!-- match: regex | also: snack -->` (the regex links the recipe to
  week-plan text on the Today page; `also` lists it under another category), then a bold
  macros line `**~450 cal · 42g protein · 11g fiber · 1g sat fat**`, a line with servings
  and prep time, then `## Ingredients`, `## Steps`, and optional `## Swaps` / `## Notes`.

## Weekly rhythm
- Weeks run **Wednesday -> Tuesday** (grocery day to fast day). Lunches are two 3-day
  batches: Wed-Fri one rotisserie chicken; Sat-Mon a batch made Fri night or Sat
  (overnight oats, turkey taco meat, or air fryer chicken + rice, rotating). One-off meals
  are fine to fill gaps. Each week gets its own `weeks/YYYY-MM-DD.md` (the Wednesday date).
- Thursday: weigh-in (morning, before coffee/food) and eating-out night.
- Tuesday: fast day; that night build the grocery list and ask what the wife is cooking.
- Wednesday morning: groceries.
- Friday (sometimes Saturday): date night.
- Wife cooks many dinners; plan Meal 1 and the snack clean so dinner has room.

## Nutrition numbers
- `food/common-meals.md`: wife's regular dinners, eating out, drinks (Match regex | Cal |
  Protein | Fiber | Sat fat). They feed the Today page's food picker. Add her dinners there
  as James describes them.
- Pasted "Copy week" text from the page: log each line with `tools/log.py food`.
Estimates are from typical values. When James gives a label number, use it and update the file.

## After any change
Run `.venv/bin/python build.py`, then commit `index.html` with the markdown changes and push.
