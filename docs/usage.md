# Usage guide

This guide covers installing `routing-engine` in another Python project and using its public API.

## Contents

- [1. Requirements and installation](#1-requirements-and-installation)
  - [1.1. Add OSM later without changing the installed engine](#11-add-osm-later-without-changing-the-installed-engine)
- [2. Quick start](#2-quick-start-a-reusable-example-network)
- [3. Coordinates and snapping](#3-coordinates-and-snapping)
  - [3.1. Create points directly](#31-create-points-directly)
  - [3.2. Load points from CSV or JSON](#32-load-points-from-csv-or-json)
- [4. Routing methods](#4-routing-methods)
  - [4.1. Method overview](#41-choose-a-routing-method)
  - [4.2. Shortest route](#42-find-the-shortest-route)
  - [4.3. Fastest route](#43-find-the-fastest-route)
  - [4.4. Route through ordered stops](#44-route-through-an-ordered-sequence-of-stops)
  - [4.5. Speed profiles](#45-speed-profiles)
  - [4.6. Distance matrix](#46-build-a-distance-matrix)
  - [4.7. Travel-time matrix](#47-build-a-travel-time-matrix)
- [5. OpenStreetMap provider](#5-openstreetmap-provider)
- [6. Errors and limitations](#6-errors-and-limitations)

## 1. Requirements and installation

The package requires Python 3.10 or newer. Install the current GitHub release, `v0.1.0`, for a reproducible version:

```bash
python -m pip install "routing-engine @ git+https://github.com/jordan060998/routing-engine.git@v0.1.0"
```

To install a different release, replace `v0.1.0` with another existing tag. To install the latest development code from the default branch instead, omit the tag; that code can change over time:

```bash
python -m pip install "routing-engine @ git+https://github.com/jordan060998/routing-engine.git"
```

The OpenStreetMap provider requires optional dependencies. Install them with the `osm` extra, including when loading an existing GraphML cache:

```bash
python -m pip install "routing-engine[osm] @ git+https://github.com/jordan060998/routing-engine.git@v0.1.0"
```

### 1.1. Add OSM later without changing the installed engine

First check the installed package version in the same Python environment:

```bash
python -m pip show routing-engine
```

Use the `Version` value to select the matching release tag, then install `[osm]` from that tag. For example, if the installed version is `0.1.0` and the repository has a `v0.1.0` tag:

```bash
python -m pip install "routing-engine[osm] @ git+https://github.com/jordan060998/routing-engine.git@v0.1.0"
```

Run this in the same Python environment. The tag must exist and its `pyproject.toml` must declare the `osm` extra. This installs the tagged release snapshot; it does not necessarily preserve untagged commits that may have been present in a development-branch installation.

If you installed from an untagged Git branch and need to preserve its exact commit rather than switch to the matching release tag, pip records the original commit in `direct_url.json`. Inspect it with:

```bash
python -c "import importlib.metadata as m; print(m.distribution('routing-engine').read_text('direct_url.json'))"
```

Use the recorded `commit_id` in the installation URL:

```bash
python -m pip install "routing-engine[osm] @ git+https://github.com/jordan060998/routing-engine.git@COMMIT_ID"
```

Replace `COMMIT_ID` with the recorded hash. This selected commit must define the `osm` extra. If the metadata is unavailable, or the old commit does not define the extra, install the OSM dependencies directly instead:

```bash
python -m pip install osmnx geopandas
```

This adds the OSM dependencies without requesting a different `routing-engine` source revision, though pip may adjust shared dependencies to satisfy package requirements.

The distribution name is `routing-engine`; its import package is `routing_engine`.

## 2. Quick start: a reusable example network

The synthetic provider creates a small directed network in memory and needs no internet connection or GIS dependencies. This example is reused below to demonstrate the routing methods. The direct `A -> D` road is shorter, while the route through `B` and `C` is faster under the operational speed profile.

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
    "C": Coordinate(lat=-8.0820, lon=-79.0020),
    "D": Coordinate(lat=-8.0820, lon=-79.0000),
}

provider = SyntheticNetworkProvider(
    nodes=[
        SyntheticNode(point_id, coordinate)
        for point_id, coordinate in points.items()
    ],
    edges=[
        SyntheticEdge(
            "A",
            "D",
            length_m=400.0,
            road_type=RoadType.RESIDENTIAL,
        ),
        SyntheticEdge("A", "B", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("B", "C", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("C", "D", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge(
            "D",
            "A",
            length_m=500.0,
            road_type=RoadType.PRIMARY,
        ),
    ],
)

engine = RoutingEngine(
    provider=provider,
    strategy=DijkstraStrategy(),
    profile=OPERATIONAL_PROFILE,
)
```

The examples in the following sections assume that `points` and `engine` have been created as above. In a real project, replace the synthetic provider with a provider for your road network.

## 3. Coordinates and snapping

Create public coordinates with `Coordinate(lat=..., lon=...)`:

- Latitude must be finite and in `[-90, 90]`.
- Longitude must be finite and in `[-180, 180]`.
- Invalid coordinates raise `InvalidCoordinateError`.
- `Coordinate.distance_to(...)` returns Haversine distance in meters.

The engine snaps each input coordinate to the nearest network node using geodesic distance; it does not snap to the closest road segment and does not enforce a maximum snap distance. A coordinate outside the loaded network area is still snapped to its nearest node, which may be far away. Check `origin_snap_m` and `destination_snap_m` on routes or `snap_reports` on matrices if your application needs to reject large adjustments. Route `coordinates` are the network-node coordinates that form the route. If both endpoints snap to the same node, the route has zero network distance and travel time.

Provider-specific node IDs (for example, OSM `osmid` values) are not part of the public API.

### 3.1. Create points directly

For a small, fixed set of points, create a mapping from your own IDs to `Coordinate` objects. No file-loading step is needed:

```python
from routing_engine import Coordinate, OptimizationCriterion

points = {
    "D0": Coordinate(lat=-8.0800, lon=-79.0000),
    "C1": Coordinate(lat=-8.0800, lon=-79.0020),
    "C2": Coordinate(lat=-8.0820, lon=-79.0020),
}

matrix = engine.time_matrices(points)

# route_through uses the order you provide; it does not choose the stop order.
visit_order = ("D0", "C1", "C2")
route = engine.route_through(
    tuple(points[point_id] for point_id in visit_order),
    criterion=OptimizationCriterion.TIME,
)
```

Use the point IDs as mapping keys when building matrices. `route_through` accepts only the ordered coordinates, so look up each ID in the desired order before calling it.

### 3.2. Load points from CSV or JSON

`RoutingEngine` does not read CSV or JSON files directly. The application reads the file, converts each latitude and longitude to a `Coordinate`, and passes those coordinates to the engine. Use a mapping from point IDs to coordinates for matrices, or an ordered sequence for `route_through`.
Point IDs must be unique strings or integers. Validate uniqueness while loading a file: assigning duplicate IDs to a Python dictionary would silently replace an earlier point.

For a CSV with columns `id,lat,lon`:

```csv
id,lat,lon
D0,-8.0733717,-79.0189227
C1,-8.0754408,-78.9937195
```

Load it with Python's standard `csv` module:

```python
import csv
from pathlib import Path

from routing_engine import Coordinate

with Path("points.csv").open(encoding="utf-8-sig", newline="") as file:
    points = {}
    for row in csv.DictReader(file):
        point_id = row["id"].strip()
        if point_id in points:
            raise ValueError(f"Duplicate point ID: {point_id}")
        points[point_id] = Coordinate(
            lat=float(row["lat"]),
            lon=float(row["lon"]),
        )
```

For JSON, a list of objects with the same fields can be converted in the same way:

```json
[
  {"id": "D0", "lat": -8.0733717, "lon": -79.0189227},
  {"id": "C1", "lat": -8.0754408, "lon": -78.9937195}
]
```

```python
import json
from pathlib import Path

from routing_engine import Coordinate

rows = json.loads(Path("points.json").read_text(encoding="utf-8"))
points = {}
for row in rows:
    point_id = row["id"]
    if point_id in points:
        raise ValueError(f"Duplicate point ID: {point_id}")
    points[point_id] = Coordinate(
        lat=float(row["lat"]),
        lon=float(row["lon"]),
    )
```

Then pass the mapping directly to a matrix method. For a route, explicitly select the visit order and create a sequence:

The following calls assume `engine` has been initialized with a network that covers the imported coordinates. The synthetic graph from the quick start only covers its own sample points.

```python
from routing_engine import OptimizationCriterion

matrix = engine.time_matrices(points)
visit_order = ("D0", "C1")
route = engine.route_through(
    tuple(points[point_id] for point_id in visit_order),
    criterion=OptimizationCriterion.TIME,
)
```

Creating `Coordinate` validates latitude and longitude. File parsing, missing fields, and point ordering remain the responsibility of the application.

## 4. Routing methods

### 4.1. Choose a routing method

`RoutingEngine` exposes five calculation methods:

| Method | Inputs | Path selection |
| --- | --- | --- |
| `shortest_route(origin, destination)` | Two coordinates | Minimum network distance |
| `fastest_route(origin, destination)` | Two coordinates | Minimum travel time |
| `route_through(points, criterion)` | An ordered sequence of two or more coordinates | Applies the selected criterion to each consecutive pair |
| `distance_matrices(points)` | A mapping of point IDs to coordinates | Minimum-distance path for each pair |
| `time_matrices(points)` | A mapping of point IDs to coordinates | Minimum-time path for each pair |

The network is directed, so a route from A to B does not imply that a route from B to A exists. Both point-to-point methods return a `Route` with distance and travel time for the same selected path.

### 4.2. Find the shortest route

Use `shortest_route` when distance is the primary objective:

```python
shortest = engine.shortest_route(points["A"], points["D"])

print(shortest.criterion)       # OptimizationCriterion.DISTANCE
print(f"{shortest.distance_m:.1f} m")      # 400.0 m
print(f"{shortest.travel_time_min:.2f} min") # 1.60 min
print(shortest.coordinates)     # coordinates for the direct A -> D road
```

The route is selected by summed edge length. Its reported travel time is for that same route; it is not necessarily the fastest available option.

### 4.3. Find the fastest route

Use `fastest_route` when estimated travel time is the primary objective:

```python
fastest = engine.fastest_route(points["A"], points["D"])

print(fastest.criterion)       # OptimizationCriterion.TIME
print(f"{fastest.distance_m:.1f} m")      # 600.0 m
print(f"{fastest.travel_time_min:.2f} min") # 1.20 min
print(fastest.coordinates)     # coordinates for A -> B -> C -> D
```

Travel time is computed per edge from its length and the active speed profile. In this example, the longer primary-road path is faster than the shorter residential road. See [Speed profiles](#45-speed-profiles) to change the profile.

### 4.4. Route through an ordered sequence of stops

Use `route_through` when the visit order is already known:

```python
from routing_engine import OptimizationCriterion

stops = (points["A"], points["B"], points["C"], points["D"])
through_stops = engine.route_through(
    stops,
    criterion=OptimizationCriterion.TIME,
)

print(f"{through_stops.distance_m:.1f} m")      # 600.0 m
print(f"{through_stops.travel_time_min:.2f} min") # 1.20 min
print(through_stops.coordinates)     # full network polyline, including road nodes
```

The engine routes each consecutive pair (`A -> B`, then `B -> C`, then `C -> D`), concatenates the resulting coordinates, and sums the distance and travel time. It does **not** reorder stops or find the best order in which to visit them. At least two coordinates are required; a sequence of two is valid and contains one leg. If any consecutive pair has no directed route, `NoRouteFoundError` is raised.

The returned `Route.origin` and `Route.destination` are the first and last input coordinates. Its snap distances describe those endpoints.

### 4.5. Speed profiles

Travel time is calculated per edge as:

```text
travel_time_minutes = (length_meters / 1000 / speed_kph) * 60
```

The profile determines the speed for each road type; unknown types use its fallback speed. All speeds must be finite and greater than zero.

The package supplies `OPERATIONAL_PROFILE` and `MAX_LEGAL_PROFILE`. Change the active profile without rebuilding the network:

```python
from routing_engine import MAX_LEGAL_PROFILE

engine.profile = MAX_LEGAL_PROFILE
fastest = engine.fastest_route(points["A"], points["D"])
```

If no profile is supplied when constructing `RoutingEngine`, it defaults to `OPERATIONAL_PROFILE`.

### 4.6. Build a distance matrix

Pass a mapping from application-level point IDs to coordinates. The keys are retained in `point_ids` and can be used with the result's lookup methods:

The matrix examples use `OPERATIONAL_PROFILE` so their travel-time values are consistent even if you ran the profile-changing example above.

```python
matrix_points = {
    "depot": points["A"],
    "north": points["B"],
    "east": points["C"],
    "destination": points["D"],
}

engine.profile = OPERATIONAL_PROFILE
distance_matrix = engine.distance_matrices(matrix_points)
```

`distance_matrices` selects the minimum-distance route independently for each directed pair. The returned `RoutingMatrix` includes the distance and travel time measured along that selected path:

```python
print(distance_matrix.criterion)  # OptimizationCriterion.DISTANCE
print(f"{distance_matrix.get_distance('depot', 'destination'):.1f} m")  # 400.0 m
print(f"{distance_matrix.get_time('depot', 'destination'):.2f} min")    # 1.60 min
```

### 4.7. Build a travel-time matrix

Use `time_matrices` when estimated travel time is the optimization objective:

```python
time_matrix = engine.time_matrices(matrix_points)

print(time_matrix.criterion)  # OptimizationCriterion.TIME
print(f"{time_matrix.get_distance('depot', 'destination'):.1f} m")  # 600.0 m
print(f"{time_matrix.get_time('depot', 'destination'):.2f} min")    # 1.20 min
```

In the example, the distance matrix chooses the 400 m residential road, while the time matrix chooses the 600 m primary-road path. Each result contains **both** `distance_m` (meters) and `travel_time_min` (minutes); those values describe the same selected path, and the `criterion` field identifies how it was chosen.

The matrix fields are tuples indexed by row and column in `point_ids` order. Prefer the public accessors when looking up points by ID:

```python
distance_m = time_matrix.get_distance("depot", "destination")
travel_time_min = time_matrix.get_time("depot", "destination")
is_reachable = time_matrix.is_reachable("depot", "destination")
```

Additional matrix behavior:

- Point IDs must be unique `str` or `int` values.
- `reachable` indicates whether each directed pair has a route; diagonal entries are reachable with zero cost.
- A pair with no directed route has `math.inf` for both costs and `reachable=False`.
- External optimizers can use `is_reachable(origin_id, destination_id)` to exclude impossible transitions instead of substituting an arbitrary large cost.
- An input point snapped to a graph node with no incoming or outgoing edges causes `NoRouteFoundError`. Other unreachable directed pairs remain in the matrix with infinite costs.
- `snap_reports` provides each input point's snapped coordinate and adjustment distance.

## 5. OpenStreetMap provider

Install the optional dependencies with the `osm` extra. To route with OpenStreetMap, provide a GeoJSON polygon covering the area and coordinates inside that area:

```python
from routing_engine import (
    Coordinate,
    DijkstraStrategy,
    OSMNetworkProvider,
    OPERATIONAL_PROFILE,
    RoutingEngine,
)

provider = OSMNetworkProvider(
    geojson_path="area.geojson",
    cache_path="cache/area.graphml",
)
engine = RoutingEngine(
    provider=provider,
    strategy=DijkstraStrategy(),
    profile=OPERATIONAL_PROFILE,
)

# Replace these sample coordinates with points covered by area.geojson.
origin = Coordinate(lat=-8.0800, lon=-79.0000)
destination = Coordinate(lat=-8.0820, lon=-79.0000)

route = engine.fastest_route(origin, destination)
print(f"Distance: {route.distance_m:.1f} m")
print(f"Estimated travel time: {route.travel_time_min:.2f} min")
```

On the first run, the provider downloads the road network from OpenStreetMap and saves it to the GraphML cache. Later runs load that cache instead. If the cache already exists, it takes priority over the GeoJSON file and is loaded as-is; changing the GeoJSON or provider options does not rebuild or filter the existing cache.

- At least one of `geojson_path` or `cache_path` is required.
- If the cache does not exist, `geojson_path` must point to an existing GeoJSON boundary; the downloaded network is saved to `cache_path` when provided.
- GeoJSON geometries without a CRS are assumed to use EPSG:4326.
- `network_type` defaults to `drive` and is passed to OSMnx.
- `strongly_connected_only=True` (the default) keeps only the largest strongly connected component when building a new network from GeoJSON. It does not filter an existing GraphML cache.

For meaningful snapping, choose points within the area covered by the loaded network. The engine snaps them to network nodes, so route results also report the endpoint snap distances. To apply a changed boundary or component-filtering option, build and save a new cache.

OSM highway tags are normalized to the provider-neutral `RoadType` enum; provider-specific attributes stay within the adapter. The first network download requires internet access; subsequent runs can use the GraphML cache.

## 6. Errors and limitations

Public exceptions derive from `RoutingEngineError`:

- `InvalidCoordinateError`: invalid latitude or longitude.
- `InvalidSpeedProfileError`: invalid or non-positive speed values.
- `InvalidMatrixInputError`: empty points or malformed or duplicate matrix inputs.
- `NoRouteFoundError`: a point-to-point route or a consecutive `route_through` leg has no directed path. Matrix methods instead mark an unreachable pair with `math.inf` costs and `reachable=False`; they raise this error if an input point is completely disconnected from the network.
- `ValueError`: `route_through` receives fewer than two coordinates, or `OSMNetworkProvider` is created without a GeoJSON or cache path.
- `FileNotFoundError`: a required GeoJSON boundary or GraphML cache is missing.

All domain errors derive from `RoutingEngineError`. `AStarStrategy` is reserved for a future release and currently raises `NotImplementedError`. The synthetic provider and Dijkstra strategy are intended for local testing and demonstrations. Snapping is to network nodes, not road segments, and no live external routing API provider is included.
