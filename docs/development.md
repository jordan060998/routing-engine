# Development and architecture

This guide describes the development setup, design boundaries, and technical contracts for `routing-engine`. See [Contributing](../CONTRIBUTING.md) for contribution guidance.

## Development setup

From the repository root, install the package in editable mode with its development dependencies:

```bash
python -m pip install -e ".[dev]"
```

To work on the OpenStreetMap provider as well, install the `osm` extra:

```bash
python -m pip install -e ".[dev,osm]"
```

## Architecture

The package follows ports-and-adapters boundaries:

- `domain`: immutable entities and value objects without external GIS dependencies.
- `application`: routing use cases and ports for providers and strategies.
- `adapters/providers`: network sources such as OSM and synthetic graphs.
- `adapters/algorithms`: minimum-path implementations.

The distribution is installed as `routing-engine` and imported as `routing_engine`.

## Provider contract

Provider implementations receive the public API contract and expose a normalized directed `nx.MultiDiGraph` with:

- Node attributes: `lat`, `lon`.
- Directed edge attributes: `length_m`, `road_type`, and optional `name`.

Keep provider-specific identifiers and attributes inside the adapter. In particular, OSM node IDs are not part of the public API.

## Routing behavior

The built-in routing strategy is `DijkstraStrategy`. `AStarStrategy` is not implemented and raises `NotImplementedError`.

Routing operates on a directed graph. A path in one direction does not guarantee a path in the reverse direction. Distances and travel times returned for a route describe the same selected path; matrix methods select paths by their respective distance or time criteria.

## Testing and examples

Run the test suite from the repository root:

```bash
pytest -v
```

The synthetic demonstration can be run with:

```bash
python examples/basic_demo.py
```

Use a synthetic provider for local examples and tests that should not require network access or GIS dependencies. For setup details, see [Contributing](../CONTRIBUTING.md); for public API examples, see the [Usage guide](usage.md).
