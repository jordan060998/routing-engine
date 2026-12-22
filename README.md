# routing-engine

A modular, provider-agnostic road routing engine built with **Hexagonal Architecture (Ports and Adapters)**, lightweight Domain-Driven Design value objects, and **NetworkX**.

## Features

- Stable public API based on `Coordinate(latitude, longitude)`.
- Explicit routing methods: `shortest_route`, `fastest_route`, `distance_matrices`, and `time_matrices`.
- Consistent matrices whose distance and travel-time values describe the same selected path.
- Configurable speed profiles: `OPERATIONAL_PROFILE` and `MAX_LEGAL_PROFILE`.
- Replaceable network providers and routing strategies.
- Built-in providers: `SyntheticNetworkProvider` and `OSMNetworkProvider`.
- Built-in strategy: `DijkstraStrategy`. `AStarStrategy` is reserved for a future release.

## Installation

Requires Python 3.10 or newer.

### Development installation

From the `routing-engine` repository root:

```bash
# Core package and development tools
python -m pip install -e ".[dev]"

# Development tools plus OpenStreetMap support
python -m pip install -e ".[dev,osm]"
```

### Use in another project

Install a local checkout directly from its Windows or relative path:

```bash
python -m pip install "C:\Users\JORDAN\Documents\Projects\routing-engine"
```

Use editable installation while developing the engine and consuming application together:

```bash
python -m pip install -e "C:\Users\JORDAN\Documents\Projects\routing-engine"
```

When the repository is published on Git, you can install it by URL:

```bash
python -m pip install "git+https://github.com/USER/routing-engine.git"

# Optional: select a branch, tag, commit, or release
python -m pip install "git+https://github.com/USER/routing-engine.git@v0.1.0"
```

To include OpenStreetMap support in another project:

```bash
python -m pip install "C:\Users\JORDAN\Documents\Projects\routing-engine[osm]"
```

You can also build and install a wheel. Run this from the `routing-engine` repository:

```bash
python -m pip install build
python -m build
python -m pip install dist\routing_engine-0.1.0-py3-none-any.whl
```

The distribution name is `routing-engine`, while the Python import package is `routing_engine`:

```python
from routing_engine import Coordinate, RoutingEngine
```

## Quick start

The synthetic provider allows routing without internet access or GIS dependencies:

```python
from routing_engine import (
    Coordinate,
    DijkstraStrategy,
    OPERATIONAL_PROFILE,
    RoadType,
    RoutingEngine,
    SyntheticEdge,
    SyntheticNetworkProvider,
    SyntheticNode,
)

points = {
    "A": Coordinate(lat=-8.0800, lon=-79.0000),
    "B": Coordinate(lat=-8.0800, lon=-79.0020),
}

provider = SyntheticNetworkProvider(
    nodes=[SyntheticNode(point_id, coordinate) for point_id, coordinate in points.items()],
    edges=[
        SyntheticEdge(
            "A",
            "B",
            length_m=250.0,
            road_type=RoadType.PRIMARY,
        )
    ],
)

engine = RoutingEngine(
    provider=provider,
    strategy=DijkstraStrategy(),
    profile=OPERATIONAL_PROFILE,
)

shortest = engine.shortest_route(points["A"], points["B"])
print(shortest.distance_m)       # meters
print(shortest.travel_time_min)  # minutes
```

Provider-specific node IDs, such as OSM `osmid` values, are not part of the public API.

## Coordinate contract

All public coordinates use:

```python
Coordinate(lat=-8.0800, lon=-79.0000)
```

- `lat` must be a finite number in `[-90, 90]`.
- `lon` must be a finite number in `[-180, 180]`.
- Invalid coordinates raise `InvalidCoordinateError`.
- `Coordinate.distance_to(...)` uses Haversine distance over a mean-Earth sphere and returns meters.

## Point snapping

The engine snaps each input coordinate to the nearest network node using geodesic distance. It does not currently snap to the closest road segment.

Route results include:

- `origin_snap_m`: distance between the origin coordinate and its snapped node.
- `destination_snap_m`: distance between the destination coordinate and its snapped node.
- `coordinates`: network node coordinates that form the route.

A route whose origin and destination snap to the same node has zero network distance and travel time.

## Routing

### Point-to-point routing

```python
shortest = engine.shortest_route(origin, destination)
fastest = engine.fastest_route(origin, destination)
```

- `shortest_route` minimizes edge length.
- `fastest_route` minimizes travel time using the active `SpeedProfile`.
- A route reports both distance and travel time. These values describe the same selected path.
- Routing is performed on a directed `nx.MultiDiGraph`, so a valid route in one direction does not imply a valid reverse route.

To trace an already ordered sequence of points, select the optimization criterion for each consecutive pair:

```python
from routing_engine import OptimizationCriterion

route = engine.route_through(
    (origin, stop, destination),
    criterion=OptimizationCriterion.TIME,
)
coordinates = route.coordinates
```

`route_through` returns a `Route` with the full polyline in `coordinates`, including intermediate road-network nodes, and aggregated distance and travel time. Its origin and destination are the first and last input points. It does not choose the visit order. At least two points are required, and a pair with no valid directed route raises `NoRouteFoundError`.

### Travel-time calculation

Travel time is calculated per edge using:

```text
travel_time_minutes = (length_meters / 1000 / speed_kph) * 60
```

The road-type speed profile controls the speed for each edge. Unknown road types use the profile fallback speed. Every profile and fallback speed must be finite and greater than zero.

The supplied presets are:

- `OPERATIONAL_PROFILE`: realistic operational speeds for urban patrol scenarios.
- `MAX_LEGAL_PROFILE`: urban maximum-speed reference values.

The profile can be changed at runtime without rebuilding the network:

```python
engine.profile = MAX_LEGAL_PROFILE
fastest = engine.fastest_route(origin, destination)
```

## Matrices

```python
matrix = engine.distance_matrices({"A": point_a, "B": point_b})
time_matrix = engine.time_matrices({"A": point_a, "B": point_b})
```

- Point IDs must be unique `str` or `int` values.
- `distance_matrices` selects each path by minimum distance.
- `time_matrices` selects each path by minimum travel time.
- `distance_m` contains meters.
- `travel_time_min` contains minutes.
- Both matrices in a result describe the paths selected for that result's `criterion`.
- `snap_reports` records the snapped coordinate and adjustment distance for every input point.
- Pairs without a directed route have `math.inf` costs and `reachable=False`; a completely disconnected point raises `NoRouteFoundError`.

Use the public accessors for named lookups:

```python
matrix.get_distance("A", "B")
matrix.get_time("A", "B")
matrix.is_reachable("A", "B")
```

## OpenStreetMap provider

Install the optional dependencies:

```bash
pip install -e ".[dev,osm]"
```

Create a provider from a GeoJSON boundary or a cached GraphML network:

```python
from routing_engine import OSMNetworkProvider, RoutingEngine, DijkstraStrategy

provider = OSMNetworkProvider(
    geojson_path="area.geojson",
    cache_path="cache/el_porvenir.graphml",
)

engine = RoutingEngine(
    provider=provider,
    strategy=DijkstraStrategy(),
)
```

Constructor behavior:

- At least one of `geojson_path` or `cache_path` is required.
- An existing cache has priority over GeoJSON and is loaded without downloading the network again.
- Without an existing cache, the provider downloads the polygon network and saves it to `cache_path` when a cache path is provided.
- GeoJSON geometries with no CRS are assumed to use EPSG:4326.
- `strongly_connected_only=True` retains the largest strongly connected component.
- `network_type` defaults to `drive` and is passed to OSMnx.

OSM highway tags are normalized into the provider-neutral `RoadType` enum. Provider-specific attributes remain inside the adapter.

## Error handling

The public exceptions derive from `RoutingEngineError`:

- `InvalidCoordinateError`: invalid latitude or longitude.
- `InvalidSpeedProfileError`: invalid or non-positive speed values.
- `InvalidMatrixInputError`: empty points or malformed or duplicate matrix inputs.
- `NoRouteFoundError`: no valid directed route exists between the requested nodes.
- `RoutingEngineError`: base exception for normalized routing and network errors.

```python
from routing_engine import NoRouteFoundError

try:
    route = engine.shortest_route(origin, destination)
except NoRouteFoundError:
    print("No directed route is available.")
```

## Architecture

The package follows ports-and-adapters boundaries:

- `domain`: immutable entities and value objects with no external GIS dependencies.
- `application`: routing use cases and ports for providers and strategies.
- `adapters/providers`: network sources such as OSM and synthetic graphs.
- `adapters/algorithms`: minimum-path implementations.

Provider implementations receive the public API contract and expose a normalized `nx.MultiDiGraph` with these attributes:

- Nodes: `lat`, `lon`
- Directed edges: `length_m`, `road_type`, and optional `name`

## Current limitations

- `AStarStrategy` is not implemented and raises `NotImplementedError`.
- The synthetic provider and Dijkstra strategy are intended for local testing and demonstrations.
- Point snapping uses network nodes, not spatial edge geometry.
- No live external routing API provider is included.

## Tests

Run the local suite:

```bash
pytest -v
```

Run the synthetic demonstration:

```bash
python examples/basic_demo.py
```
