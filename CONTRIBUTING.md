# Contributing

Thanks for looking. This tool checks ArduPilot flight logs for regressions.

## Set up

Python 3.10 or newer. CI runs the tests on 3.10 and 3.13.

```
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -e ".[dev,sysid,px4,demo]"
python -m pytest -q -rs
```

The install line is the same one CI uses. Without the extras, `tests/test_batch.py` and `tests/test_ulog.py` fail at import. The web demo runs with `streamlit run app.py`.

## Tests

- `python -m pytest -q -rs` runs everything and lists each skipped test with its reason.
- Some tests skip because they need flight logs that are not in the repo. Each skip message says what is missing.
- `python scripts/fetch_autotest.py ArduCopter-TerrainFailsafe` downloads ArduPilot CI logs (see the README).

## Where to start

Issues labelled [good first issue](https://github.com/rkb32/autonomy-eval/labels/good%20first%20issue) or [help wanted](https://github.com/rkb32/autonomy-eval/labels/help%20wanted).

## Sending a change

1. Make a branch. Don't commit to `main`.
2. Run `python -m pytest -q` and make sure it passes.
3. Open a pull request into `main`. The `tests` workflow runs on it, and both pytest jobs must pass before it can merge.

## Where things are

- `autonomy_eval/`: the library and the command line (`autonomy-eval`).
- `app.py`: the web demo.
- `scripts/`: benchmarks and CI helpers.
- `tests/`: the tests.
- `README.md`: what each check does, and what is still open.

## Questions and data

Ask in an issue or a discussion. Don't attach real flight logs that contain personal data. Use logs you are allowed to share.

Contributions are licensed under Apache-2.0, the same as the project.
