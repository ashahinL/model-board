# Model Board

A local page that compares AI models by intelligence score, cost, price and speed. It is a rebuild of the slopalytics.com layout that runs on live data from the Artificial Analysis free API.

## Use

1. Put your Artificial Analysis API key in `.env` as `AA_API_KEY=...`, or export it.
2. Run `python3 refresh.py`. It rebuilds `index.html` and `data/models.json`.
3. Open `index.html` in a browser. You can open a chart directly, for example `index.html#cost-per-task`.

Run `python3 -m unittest` to run the tests.

## What the page does

- Scatter charts (cost vs intelligence, speed vs intelligence) with one line per model family, linked effort levels, Pareto line, Linear/Log scale, click-to-pin and hover-to-compare.
- Bar charts (cost per task, total cost, output speed, time to first token, output price), each switchable to a scatter against intelligence. Bars can be grouped by model and sorted either way.
- Model sidebar: search (`/`), reasoning-level filter, Frontier and Other groups, size tiers, right-click menu, "Show all models".
- Click a label to highlight a family. Press Escape to clear pins and highlights.
- Light and dark theme, PNG download of the current chart, settings saved in the browser.
- Engineering button: switches the score from the intelligence index to the engineering index.

## What the free API does not give

The free API has no tokens per task, time per task, coding index, context window or open-weights flag. So the Tokens and Time charts from slopalytics are not here. There is no "Code only" view; the Engineering button is the closest thing the free API supports, but it is a different benchmark. The scraping route is not an option: the Artificial Analysis Terms of Use forbid scraping the site.

## Data

All model data comes from [Artificial Analysis](https://artificialanalysis.ai/) through their free API. Their [Terms of Use and Data Platform Terms](https://artificialanalysis.ai/api-reference) apply. The snapshot in `data/models.json` belongs to them.

The Frontier list is picked automatically in `refresh.py`: the 15 model families with the highest intelligence score, from any lab.

## Layouts

The sidebar starts with the top 15 model families by intelligence score. This list is recalculated every time you run `refresh.py`. Use **Save** to store the current models and view settings under a name in your browser, then pick the name from the dropdown to bring the view back. **Link** copies a `?models=...` link to the current view.
