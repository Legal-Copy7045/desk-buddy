# Regression

The standard's suite (`profile.yaml` lists the stages). `python3 regression/run.py check` before a pull request is
marked ready; `python3 regression/run.py` for everything. The page stage needs Playwright: `npm ci && npx playwright
install chromium`.
