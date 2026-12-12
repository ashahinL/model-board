# Model Board

A local page that compares AI models by intelligence score, cost, price and speed.

## Use

1. Put your Artificial Analysis API key in `.env` as `AA_API_KEY=...`, or export it.
2. Run `python3 refresh.py`. It rebuilds `index.html` and `data/models.json`.
3. Open `index.html` in a browser.

Run `python3 -m unittest` to run the tests.

## Data

All model data comes from [Artificial Analysis](https://artificialanalysis.ai/) through their free API. Their [Terms of Use and Data Platform Terms](https://artificialanalysis.ai/api-reference) apply. The snapshot in `data/models.json` belongs to them.
