# Health Plan

Daily eating, workout, and grocery plan, published as a phone page with GitHub Pages.

## What's here
- `plan.md` - the current plan: daily schedule, eating window, weekly fast, targets, meal rotations
- `weeks/` - each week's day-by-day plan (meals, dinners, workouts), named by start date
- `groceries/` - grocery lists, named by shopping day
- `workouts/` - the workout program and baseball warm-up
- `recipes/lunch`, `recipes/snack`, `recipes/dinner` - one recipe per file; `food/` - preferences, restaurant picks
- `build.py` - builds the phone page (`index.html`)
- `tools/log.py` - adds weigh-ins, BP, food totals, and notes to the private tracker

Personal numbers (weight, BP, labs, daily food totals) are kept out of this repo, in
`Health Tracker.xlsx` on OneDrive.

## Update the page
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # first time
.venv/bin/python build.py
git add -A && git commit -m "..." && git push
```
GitHub Pages serves the repo root from `main`.

Page links: `#today`, `#today/2026-12-02`, `#recipes`, `#recipes/lunch`,
`#recipes/lunch/overnight-oats`, `#workout`, `#week`, `#groceries`, `#plan`.
Checkboxes are saved in the phone's browser only.
