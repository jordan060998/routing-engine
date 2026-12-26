# Contributing

Thanks for your interest in improving `routing-engine`.

## Development setup and technical guide

Follow [Development and architecture](docs/development.md) to set up an editable environment, install optional development dependencies, run the tests, and learn the project's technical contracts.

## Contribution workflow

1. Start from the latest `main` and create a focused branch for your change.
2. Keep provider-specific details inside provider adapters and preserve the provider-neutral public API.
3. Add or update tests for behavior changes, and update the relevant documentation.
4. Run the relevant tests using the commands in [Development and architecture](docs/development.md).
5. Open a pull request against `main` with a summary of the change and the validation performed.

For the public API and examples, see the [Usage guide](docs/usage.md).
