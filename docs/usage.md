# Usage guide

This guide covers installing `routing-engine` in another Python project and using its public API.

## Contents

1. [Requirements and installation](#1-requirements-and-installation)
2. [Quick start](#2-quick-start-a-reusable-example-network)
3. [Coordinates and snapping](#3-coordinates-and-snapping)
4. [Routing methods](#4-routing-methods)
   - 4.1. [Method overview](#41-choose-a-routing-method)
   - 4.2. [Shortest route](#42-find-the-shortest-route)
   - 4.3. [Fastest route](#43-find-the-fastest-route)
   - 4.4. [Route through ordered stops](#44-route-through-an-ordered-sequence-of-stops)
   - 4.5. [Speed profiles](#45-speed-profiles)
   - 4.6. [Distance matrix](#46-build-a-distance-matrix)
   - 4.7. [Travel-time matrix](#47-build-a-travel-time-matrix)
5. [OpenStreetMap provider](#5-openstreetmap-provider)
6. [Errors and limitations](#6-errors-and-limitations)

## 1. Requirements and installation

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

The engine snaps each input coordinate to the nearest network node using geodesic distance; it does not snap to the closest road segment. Route results include `origin_snap_m`, `destination_snap_m`, and the network-node `coordinates` that form the route. If both endpoints snap to the same node, the route has zero network distance and travel time.

Provider-specific node IDs (for example, OSM `osmid` values) are not part of the public API.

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
- A point completely disconnected from the network causes `NoRouteFoundError`.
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

On the first run, the provider downloads the road network from OpenStreetMap and saves it to the GraphML cache. Later runs load that cache instead. If the cache already exists, it takes priority over the GeoJSON file.

- At least one of `geojson_path` or `cache_path` is required.
- If the cache does not exist, `geojson_path` must point to an existing GeoJSON boundary; the downloaded network is saved to `cache_path` when provided.
- GeoJSON geometries without a CRS are assumed to use EPSG:4326.
- `network_type` defaults to `drive` and is passed to OSMnx.

For meaningful snapping, choose points within the area covered by the loaded network. The engine snaps them to network nodes, so route results also report the endpoint snap distances. `strongly_connected_only=True` (the default) keeps only the largest strongly connected component.

OSM highway tags are normalized to the provider-neutral `RoadType` enum; provider-specific attributes stay within the adapter. The first network download requires internet access; subsequent runs can use the GraphML cache.

## 6. Errors and limitations

Public exceptions derive from `RoutingEngineError`:

- `InvalidCoordinateError`: invalid latitude or longitude.
- `InvalidSpeedProfileError`: invalid or non-positive speed values.
- `InvalidMatrixInputError`: empty points or malformed or duplicate matrix inputs.
- `NoRouteFoundError`: no valid directed route exists between the requested nodes.

`AStarStrategy` is reserved for a future release and currently raises `NotImplementedError`. The synthetic provider and Dijkstra strategy are intended for local testing and demonstrations. Snapping is to network nodes, not road segments, and no live external routing API provider is included.
