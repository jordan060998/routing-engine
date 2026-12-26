# routing-engine

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A modular, provider-agnostic road routing engine for Python. It provides point-to-point routing and distance or travel-time matrices through a stable API based on `Coordinate(lat, lon)`.

The core package uses NetworkX and includes a synthetic network provider. OpenStreetMap support is available as an optional extra.

## Requirements

- Python 3.10 or newer

## Installation

Install the package from the repository's default branch:

```bash
python -m pip install "routing-engine @ git+https://github.com/jordan060998/routing-engine.git"
```

To install OpenStreetMap support:

```bash
python -m pip install "routing-engine[osm] @ git+https://github.com/jordan060998/routing-engine.git"
```

If you need to add OSM later without changing the installed engine revision, follow the [Usage guide](docs/usage.md#11-add-osm-later-without-changing-the-installed-engine): reuse the original tag, or recover the commit for an untagged Git install.

For versioned installs, append an existing release tag to the Git URL.

## Quick start

```python
from routing_engine import (
    Coordinate,
    DijkstraStrategy,
    RoutingEngine,
    SyntheticEdge,
    SyntheticNetworkProvider,
    SyntheticNode,
)

origin = Coordinate(lat=-8.0800, lon=-79.0000)
destination = Coordinate(lat=-8.0800, lon=-79.0020)

provider = SyntheticNetworkProvider(
    nodes=[
        SyntheticNode("A", origin),
        SyntheticNode("B", destination),
    ],
    edges=[SyntheticEdge("A", "B", length_m=250.0)],
)
engine = RoutingEngine(provider=provider, strategy=DijkstraStrategy())

route = engine.shortest_route(origin, destination)
print(route.distance_m)
print(route.travel_time_min)
```

## Documentation

- [Usage guide](docs/usage.md)
- [Documentation index](docs/index.md)
