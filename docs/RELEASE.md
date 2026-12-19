# Release checklist

1. Create a clean Python 3.12 or newer virtual environment.
2. Install `python -m pip install -e '.[physics,dev]'` for the full test suite.
3. Run `python -m unittest discover -s tests -q` and
   `python -m simbridge.coverage`.
4. Run `ruff check simbridge tests` and `mypy simbridge/solvers.py`.
5. Build with `python -m pip wheel --no-deps .`.
6. Install the wheel in a fresh environment and run `simbridge --schemas`,
   `simbridge --skill` and `simbridge-studio`.
7. Run the hosted OS and Python test matrix. Review educator results and
   confirm the supported scope before announcing a release.

SimBridge uses the MIT License. Confirm attribution and dependency terms for each release.
