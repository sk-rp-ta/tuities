# Tuities
[![CI](https://github.com/sk-rp-ta/tuities/actions/workflows/ci.yml/badge.svg)](https://github.com/sk-rp-ta/tuities/actions/workflows/ci.yml)

A simple TUI app for stock market tracking.

## Overview
Tuities is a Python application that demonstrates the use of Poetry for dependency management and project organization. It provides a straightforward structure with a main module and corresponding tests.

## Installation
Ensure you have Poetry installed. If you don't have it, you can install it by following the instructions at [Poetry's official documentation](https://python-poetry.org/docs/#installation).

Then, navigate to the project directory and install the dependencies by running:

```bash
poetry install
```

## Usage
To start the application, execute the following command:

```bash
poetry run tuities
# or: poetry run python -m tuities
```

Your data (wallets, operations, cached exchange rates) lives in
`~/.config/tuities/tuities.db`. Set `TUITIES_DB=/path/to/file.db` to use another file —
e.g. to keep using a `database.db` from an older version.

## Running Tests
Run the tests (offline, same as CI) and linters:

```bash
poetry run pytest                 # add --cov for coverage, --run-network for live Yahoo Finance tests
poetry run ruff check .
poetry run ruff format --check .
```

CI runs on every push and pull request via GitHub Actions (`.github/workflows/ci.yml`).

## Contributing
Contributions are welcome! Feel free to submit a pull request or open an issue with suggestions or improvements.