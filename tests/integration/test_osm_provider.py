from pathlib import Path

import networkx as nx
import pytest

from routing_engine import (
    Coordinate,
    DijkstraStrategy,
    OSMNetworkProvider,
    RoadType,
    RoutingEngine,
)
from routing_engine.application.ports import (
    EDGE_LENGTH_M,
    EDGE_NAME,
    EDGE_ROAD_TYPE,
    NODE_LAT,
    NODE_LON,
)


def test_requires_geojson_or_cache_path() -> None:
    with pytest.raises(ValueError):
        OSMNetworkProvider()


def test_missing_cache_without_geojson_raises_file_not_found(tmp_path: Path) -> None:
    pytest.importorskip("osmnx")
    pytest.importorskip("geopandas")

    provider = OSMNetworkProvider(cache_path=tmp_path / "does_not_exist.graphml")
    with pytest.raises(FileNotFoundError):
        provider.load_network()


def test_loads_cached_graphml_and_normalizes_attributes(tmp_path: Path) -> None:
    ox = pytest.importorskip("osmnx")
    pytest.importorskip("geopandas")

    # Grafo mínimo con el esquema típico de OpenStreetMap (x, y, length, highway)
    raw = nx.MultiDiGraph(crs="EPSG:4326")
    raw.add_node(1001, x=-79.0000, y=-8.0800)
    raw.add_node(1002, x=-79.0020, y=-8.0800)
    raw.add_node(1003, x=-79.0020, y=-8.0820)

    raw.add_edge(
        1001, 1002, key=0, length=220.0, highway="primary", name="Av. Principal"
    )
    raw.add_edge(1002, 1003, key=0, length=180.0, highway="residential")
    raw.add_edge(1003, 1001, key=0, length=300.0, highway="unknown_tag", name=" ")

    cache_file = tmp_path / "sample.graphml"
    ox.save_graphml(raw, str(cache_file))

    provider = OSMNetworkProvider(cache_path=cache_file)
    network = provider.load_network()

    assert set(network.nodes) == {"1001", "1002", "1003"}
    node_attrs = network.nodes["1001"]
    assert NODE_LAT in node_attrs and NODE_LON in node_attrs
    assert "x" not in node_attrs and "y" not in node_attrs

    e1 = network.get_edge_data("1001", "1002")[0]
    assert e1[EDGE_LENGTH_M] == pytest.approx(220.0)
    assert e1[EDGE_ROAD_TYPE] == RoadType.PRIMARY
    assert e1[EDGE_NAME] == "Av. Principal"
    assert "highway" not in e1 and "length" not in e1

    e2 = network.get_edge_data("1002", "1003")[0]
    assert e2[EDGE_ROAD_TYPE] == RoadType.RESIDENTIAL
    assert e2[EDGE_NAME] is None

    e3 = network.get_edge_data("1003", "1001")[0]
    assert e3[EDGE_ROAD_TYPE] == RoadType.OTHER
    assert e3[EDGE_NAME] is None

    # Verifica integración completa con RoutingEngine y DijkstraStrategy
    engine = RoutingEngine(provider=provider, strategy=DijkstraStrategy())
    route = engine.fastest_route(
        Coordinate(lat=-8.08001, lon=-79.00001),
        Coordinate(lat=-8.08201, lon=-79.00201),
    )
    assert route.distance_m == pytest.approx(400.0)
    # 220 m a 30 km/h (0.44 min) + 180 m a 15 km/h (0.72 min) = 1.16 min
    assert route.travel_time_min == pytest.approx(1.16)