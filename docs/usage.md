# Usage guide

This guide covers installing `routing-engine` in another Python project and using its public API.

## Requirements and installation

The package requires Python 3.10 or newer. Install the latest version from GitHub:

```bash
python -m pip install "routing-engine @ git+https://github.com/jordan060998/routing-engine.git"
```

To install a specific release tag:

```bash
python -m pip install "routing-engine @ git+https://github.com/jordan060998/routing-engine.git@v0.1.0"
```

The OpenStreetMap provider requires optional dependencies. Install them with the `osm` extra:

```bash
python -m pip install "routing-engine[osm] @ git+https://github.com/jordan060998/routing-engine.git"
```

The distribution name is `routing-engine`; its import package is `routing_engine`.

## Quick start with a synthetic network

The synthetic provider creates a small network in memory and needs no internet connection or GIS dependencies:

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
    nodes=[
        SyntheticNode(point_id, coordinate)
        for point_id, coordinate in points.items()
    ],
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

route = engine.shortest_route(points["A"], points["B"])
print(route.distance_m)       # meters
print(route.travel_time_min)  # minutes
```

## Coordinates and snapping

Create public coordinates with `Coordinate(lat=..., lon=...)`:

- Latitude must be finite and in `[-90, 90]`.
- Longitude must be finite and in `[-180, 180]`.
- Invalid coordinates raise `InvalidCoordinateError`.
- `Coordinate.distance_to(...)` returns Haversine distance in meters.

The engine snaps each input coordinate to the nearest network node using geodesic distance; it does not snap to the closest road segment. Route results include `origin_snap_m`, `destination_snap_m`, and the network-node `coordinates` that form the route. If both endpoints snap to the same node, the route has zero network distance and travel time.

Provider-specific node IDs (for example, OSM `osmid` values) are not part of the public API.

## Point-to-point routing

```python
shortest = engine.shortest_route(origin, destination)
fastest = engine.fastest_route(origin, destination)
```

- `shortest_route` minimizes edge length.
- `fastest_route` minimizes travel time using the active `SpeedProfile`.
- Both results report distance and travel time for the same selected path.
- The network is directed; a route in one direction does not imply a route in reverse.

To trace an already ordered sequence of points, use `route_through`:

```python
from routing_engine import OptimizationCriterion

route = engine.route_through(
    (origin, stop, destination),
    criterion=OptimizationCriterion.TIME,
)
```

It returns a `Route` whose `coordinates` contain the full network polyline and whose distance and travel time are aggregated across the sequence. It does not choose the visit order. At least two points are required; a consecutive pair with no directed route raises `NoRouteFoundError`.

## Speed profiles

Travel time is calculated per edge as:

```text
travel_time_minutes = (length_meters / 1000 / speed_kph) * 60
```

The profile determines the speed for each road type; unknown types use its fallback speed. All speeds must be finite and greater than zero.

The package supplies `OPERATIONAL_PROFILE` and `MAX_LEGAL_PROFILE`. Change the active profile without rebuilding the network:

```python
engine.profile = MAX_LEGAL_PROFILE
fastest = engine.fastest_route(origin, destination)
```

## Distance and travel-time matrices

```python
matrix = engine.distance_matrices({"A": point_a, "B": point_b})
time_matrix = engine.time_matrices({"A": point_a, "B": point_b})
```

- Point IDs must be unique `str` or `int` values.
- `distance_matrices` chooses paths by minimum distance; `time_matrices` chooses by minimum travel time.
- `distance_m` is in meters and `travel_time_min` is in minutes.
- Both matrices in a result describe paths selected for that result's criterion.
- `snap_reports` contains the snapped coordinate and adjustment distance for each input point.
- Pairs without a directed route have infinite costs and `reachable=False`; a completely disconnected point raises `NoRouteFoundError`.

Use the public accessors for named lookups:

```python
matrix.get_distance("A", "B")
matrix.get_time("A", "B")
matrix.is_reachable("A", "B")
```

## OpenStreetMap provider

Install the optional dependencies with the `osm` extra, then create an `OSMNetworkProvider` from a GeoJSON boundary or a cached GraphML network:

```python
from routing_engine import DijkstraStrategy, OSMNetworkProvider, RoutingEngine

provider = OSMNetworkProvider(
    geojson_path="area.geojson",
    cache_path="cache/area.graphml",
)
engine = RoutingEngine(provider=provider, strategy=DijkstraStrategy())
```

- At least one of `geojson_path` or `cache_path` is required.
- An existing cache takes priority over GeoJSON and is loaded without downloading the network again.
- Without an existing cache, the provider downloads the polygon network and saves it to `cache_path` when provided.
- GeoJSON geometries without a CRS are assumed to use EPSG:4326.
- `strongly_connected_only=True` retains the largest strongly connected component.
- `network_type` defaults to `drive` and is passed to OSMnx.

OSM highway tags are normalized to the provider-neutral `RoadType` enum; provider-specific attributes stay within the adapter.

## Errors and limitations

Public exceptions derive from `RoutingEngineError`:

- `InvalidCoordinateError`: invalid latitude or longitude.
- `InvalidSpeedProfileError`: invalid or non-positive speed values.
- `InvalidMatrixInputError`: empty points or malformed or duplicate matrix inputs.
- `NoRouteFoundError`: no valid directed route exists between the requested nodes.

`AStarStrategy` is reserved for a future release and currently raises `NotImplementedError`. The synthetic provider and Dijkstra strategy are intended for local testing and demonstrations. Snapping is to network nodes, not road segments, and no live external routing API provider is included.
