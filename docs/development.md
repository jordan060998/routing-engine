# Development and architecture

This guide describes how the package is organized, how routing flows through its layers, and what contracts to follow when extending it. See [Contributing](../CONTRIBUTING.md) for contribution guidance and [Usage](usage.md) for the public consumer API.

## Contents

1. [Development setup](#1-development-setup)
   - 1.1. [Install the editable package](#11-install-the-editable-package)
   - 1.2. [Install optional dependencies](#12-install-optional-dependencies)
2. [Repository structure](#2-repository-structure)
   - 2.1. [Domain](#21-domain)
   - 2.2. [Application](#22-application)
   - 2.3. [Adapters](#23-adapters)
   - 2.4. [Public package API](#24-public-package-api)
3. [Architecture and execution flow](#3-architecture-and-execution-flow)
   - 3.1. [Engine initialization](#31-engine-initialization)
   - 3.2. [Point-to-point route calculation](#32-point-to-point-route-calculation)
   - 3.3. [Matrix calculation](#33-matrix-calculation)
4. [Extension contracts](#4-extension-contracts)
   - 4.1. [Network providers](#41-network-providers)
      - 4.1.1. [Normalized graph schema](#411-normalized-graph-schema)
      - 4.1.2. [Snapping contract](#412-snapping-contract)
   - 4.2. [Route strategies](#42-route-strategies)
   - 4.3. [Adding or changing public behavior](#43-adding-or-changing-public-behavior)
5. [Tests and demonstrations](#5-tests-and-demonstrations)
   - 5.1. [Test organization](#51-test-organization)
   - 5.2. [Commands](#52-commands)
6. [Behavior and current limitations](#6-behavior-and-current-limitations)
   - 6.1. [Routing semantics](#61-routing-semantics)
   - 6.2. [Implemented strategies](#62-implemented-strategies)

## 1. Development setup

The project requires Python 3.10 or newer. Its package configuration is in [`pyproject.toml`](../pyproject.toml); the distribution is named `routing-engine`, and Python code imports it as `routing_engine`.

### 1.1. Install the editable package

From the repository root, install the package in editable mode with the test dependency:

```bash
python -m pip install -e ".[dev]"
```

Editable installation makes changes under `src/routing_engine` available to the active environment without rebuilding and reinstalling the package.

### 1.2. Install optional dependencies

To work on the OpenStreetMap adapter and run its integration tests, install both development and OSM dependencies:

```bash
python -m pip install -e ".[dev,osm]"
```

The `osm` extra contains OSMnx and GeoPandas. The separately declared `pandas` extra is not required by core routing; install it only if your own integration needs pandas.

## 2. Repository structure

The package uses a ports-and-adapters design: domain concepts do not depend on GIS providers, while adapters implement the provider and algorithm ports.

### 2.1. Domain

[`src/routing_engine/domain/`](../src/routing_engine/domain/) contains the core value objects, result types, profiles, and exceptions:

- [`models.py`](../src/routing_engine/domain/models.py) defines `Coordinate`, `RoadType`, `OptimizationCriterion`, `Route`, `RoutingMatrix`, and related result types.
- [`profiles.py`](../src/routing_engine/domain/profiles.py) defines `SpeedProfile` and the built-in operational and maximum-legal presets.
- [`exceptions.py`](../src/routing_engine/domain/exceptions.py) defines the public routing exception hierarchy.

Keep this layer independent of OSMnx, GeoPandas, and provider-specific identifiers.

### 2.2. Application

[`src/routing_engine/application/`](../src/routing_engine/application/) coordinates use cases and defines the contracts between layers:

- [`engine.py`](../src/routing_engine/application/engine.py) provides the `RoutingEngine` facade and its public routing methods.
- [`use_cases.py`](../src/routing_engine/application/use_cases.py) implements point-to-point route calculation and matrix generation.
- [`ports.py`](../src/routing_engine/application/ports.py) defines `NetworkProvider`, `RouteStrategy`, `RoutingService`, graph attribute keys, and shared path helpers.

The application layer depends on these contracts rather than a concrete provider or routing algorithm.

### 2.3. Adapters

[`src/routing_engine/adapters/`](../src/routing_engine/adapters/) contains implementations of application ports:

- [`providers/`](../src/routing_engine/adapters/providers/) contains `SyntheticNetworkProvider` and `OSMNetworkProvider`.
- [`algorithms/`](../src/routing_engine/adapters/algorithms/) contains `DijkstraStrategy` and the reserved `AStarStrategy`.

Keep provider-specific formats and metadata inside their adapters. Translate them to the normalized graph contract before application code uses them.

### 2.4. Public package API

[`src/routing_engine/__init__.py`](../src/routing_engine/__init__.py) collects the supported public imports. When introducing a public type or provider, update the package exports and the user documentation instead of requiring consumers to import internal modules.

## 3. Architecture and execution flow

### 3.1. Engine initialization

`RoutingEngine` receives a `NetworkProvider`, a `RouteStrategy`, and a `SpeedProfile`. It calls `provider.load_network()` once when the engine is constructed, then reuses that loaded graph for later calculations. Changing the profile or strategy affects subsequent calculations without reloading the network; create a new engine to load a changed provider source or cache.

### 3.2. Point-to-point route calculation

For a route request, the application asks the provider to snap the input coordinates to graph nodes, then delegates path selection to the active strategy. The criterion is either distance or travel time. Travel time is calculated per edge from `length_m` and the active profile's speed for that edge's `road_type`.

The returned `Route` contains distance and travel time for the same selected path, plus the route coordinates and endpoint snap distances. `route_through` applies the selected criterion to each consecutive pair of the already ordered input points; it does not choose a visit order.

### 3.3. Matrix calculation

Matrix generation snaps all input points, groups repeated snapped nodes, and asks the strategy for paths from each unique source. The result includes both distance and travel-time matrices, with values describing the same criterion-selected path for each pair. Unreachable directed pairs are marked unreachable and have infinite costs; a completely disconnected input point raises `NoRouteFoundError`.

## 4. Extension contracts

The interfaces in [`application/ports.py`](../src/routing_engine/application/ports.py) are the implementation contracts for providers and strategies.

### 4.1. Network providers

Implement `NetworkProvider` with:

- `load_network()`, returning a normalized directed `nx.MultiDiGraph`.
- `snap_points(network, coordinates)`, returning one `SnapMatch` per input coordinate in the same order.

#### 4.1.1. Normalized graph schema

Use these provider-neutral graph attributes:

| Graph element | Required attributes | Optional attributes |
| --- | --- | --- |
| Node | `lat`, `lon` | — |
| Directed edge | `length_m`, `road_type` | `name` |

`length_m` is a finite, non-negative distance in meters. `road_type` should be a `RoadType`; an unknown or unmapped road classification should normalize to `RoadType.OTHER`. The graph is a `MultiDiGraph`, so parallel directed edges are supported. Translate source-specific fields such as OSM `x`, `y`, `length`, and `highway` inside the provider adapter; do not expose those fields as application requirements.

Graph node identifiers are internal to the provider/graph boundary and must not become part of the consumer-facing API.

#### 4.1.2. Snapping contract

Return a `SnapMatch` for each input coordinate, preserving input order. Each match contains an internal node ID, the snapped `Coordinate`, and a finite non-negative `snap_distance_m`. The current contract snaps to the nearest network node, not to a road segment.

### 4.2. Route strategies

Implement `RouteStrategy` with both `find_path(...)` and `find_paths_from_source(...)`. Each method receives the normalized graph, active profile, and `OptimizationCriterion`.

- `find_path` returns a `PathResult` for one directed origin-destination pair.
- `find_paths_from_source` returns results for reachable target nodes from one source.
- A `PathResult` contains ordered node IDs, one `Segment` per traversed edge, and aggregate distance and travel time.

The chosen path must minimize the requested criterion while reporting both metrics for that same path. For parallel edges, select the edge with the lowest weight under that criterion. Reuse the shared weighting and result-building helpers in `application/ports.py` where applicable to keep route and matrix behavior consistent.

### 4.3. Adding or changing public behavior

When adding a provider or strategy, implement the relevant port in an adapter and add focused tests for its contract. When changing consumer-visible behavior, update the domain/application tests and the [Usage guide](usage.md). If adding a public type, expose it from the package root.

## 5. Tests and demonstrations

### 5.1. Test organization

- [`tests/unit/`](../tests/unit/) covers domain models, the engine, and Dijkstra behavior using local/synthetic networks.
- [`tests/integration/test_osm_provider.py`](../tests/integration/test_osm_provider.py) covers OSM graph normalization and routing from a cached GraphML graph. It uses `pytest.importorskip` for optional OSM dependencies, so relevant cases are skipped when those dependencies are absent; it does not need to download a live OSM network.
- [`examples/basic_demo.py`](../examples/basic_demo.py) demonstrates routing with a synthetic network.

Prefer synthetic graphs for deterministic tests that should not require internet access or GIS dependencies. Add provider-specific integration coverage for input conversion, cache behavior, and normalized output.

### 5.2. Commands

Run the complete suite from the repository root:

```bash
pytest -v
```

Run only unit tests:

```bash
pytest tests/unit -v
```

Run OSM integration tests after installing the `osm` extra:

```bash
pytest tests/integration -v
```

Run the synthetic demonstration:

```bash
python examples/basic_demo.py
```

## 6. Behavior and current limitations

### 6.1. Routing semantics

The graph is directed: a path from A to B does not imply a path from B to A. Input coordinates snap to network nodes. Matrix methods optimize every ordered pair independently, and `route_through` uses the given stop order.

### 6.2. Implemented strategies

`DijkstraStrategy` is the supported minimum-path implementation. `AStarStrategy` is a placeholder and currently raises `NotImplementedError`; do not present it as a working alternative until its point-to-point and one-to-many contracts are implemented and tested.
