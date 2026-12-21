import pytest

from routing_engine.adapters.algorithms import AStarStrategy, DijkstraStrategy
from routing_engine.adapters.providers import (
    SyntheticEdge,
    SyntheticNetworkProvider,
    SyntheticNode,
)
from routing_engine.domain import (
    OPERATIONAL_PROFILE,
    Coordinate,
    NoRouteFoundError,
    OptimizationCriterion,
    RoadType,
    RoutingEngineError,
)


def _sample_nodes() -> tuple[SyntheticNode, ...]:
    return (
        SyntheticNode("A", Coordinate(lat=-8.0800, lon=-79.0000)),
        SyntheticNode("B", Coordinate(lat=-8.0800, lon=-79.0020)),
        SyntheticNode("C", Coordinate(lat=-8.0820, lon=-79.0020)),
        SyntheticNode("D", Coordinate(lat=-8.0820, lon=-79.0000)),
    )


def _sample_edges() -> tuple[SyntheticEdge, ...]:
    # Con OPERATIONAL_PROFILE:
    # A -> D (residential 15 km/h): 400 m => 1.6 min
    # A -> B -> C -> D (primary 30 km/h): 600 m => 1.2 min
    # D -> A (secondary 25 km/h, sentido único): 500 m => 1.2 min
    return (
        SyntheticEdge("A", "D", length_m=400.0, road_type=RoadType.RESIDENTIAL),
        SyntheticEdge("A", "B", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("B", "C", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("C", "D", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("D", "A", length_m=500.0, road_type=RoadType.SECONDARY),
    )


class TestDijkstraStrategy:
    def test_distinguishes_shortest_path_from_fastest_path(self) -> None:
        network = SyntheticNetworkProvider(_sample_nodes(), _sample_edges()).load_network()
        strategy = DijkstraStrategy()

        shortest = strategy.find_path(
            network, "A", "D", OPERATIONAL_PROFILE, OptimizationCriterion.DISTANCE
        )
        fastest = strategy.find_path(
            network, "A", "D", OPERATIONAL_PROFILE, OptimizationCriterion.TIME
        )

        assert shortest.node_ids == ("A", "D")
        assert shortest.distance_m == pytest.approx(400.0)
        assert shortest.travel_time_min == pytest.approx(1.6)

        assert fastest.node_ids == ("A", "B", "C", "D")
        assert fastest.distance_m == pytest.approx(600.0)
        assert fastest.travel_time_min == pytest.approx(1.2)

    def test_respects_directed_one_way_edges(self) -> None:
        network = SyntheticNetworkProvider(_sample_nodes(), _sample_edges()).load_network()
        strategy = DijkstraStrategy()

        reverse_path = strategy.find_path(
            network, "D", "A", OPERATIONAL_PROFILE, OptimizationCriterion.DISTANCE
        )
        # No puede retroceder por D -> C -> B -> A; debe usar la vía habilitada D -> A
        assert reverse_path.node_ids == ("D", "A")
        assert reverse_path.distance_m == pytest.approx(500.0)
        assert reverse_path.travel_time_min == pytest.approx(1.2)

    def test_selects_consistent_parallel_edge_in_multidigraph(self) -> None:
        # Dos tramos paralelos A -> D:
        # 1) residencial 400 m => 1.6 min (más corto)
        # 2) primaria    450 m => 0.9 min (más rápido)
        edges = _sample_edges() + (
            SyntheticEdge("A", "D", length_m=450.0, road_type=RoadType.PRIMARY),
        )
        network = SyntheticNetworkProvider(_sample_nodes(), edges).load_network()
        strategy = DijkstraStrategy()

        shortest = strategy.find_path(
            network, "A", "D", OPERATIONAL_PROFILE, OptimizationCriterion.DISTANCE
        )
        fastest = strategy.find_path(
            network, "A", "D", OPERATIONAL_PROFILE, OptimizationCriterion.TIME
        )

        assert shortest.distance_m == pytest.approx(400.0)
        assert shortest.travel_time_min == pytest.approx(1.6)

        assert fastest.node_ids == ("A", "D")
        assert fastest.distance_m == pytest.approx(450.0)
        assert fastest.travel_time_min == pytest.approx(0.9)

    def test_unreachable_node_behavior(self) -> None:
        nodes = _sample_nodes() + (
            SyntheticNode("Z", Coordinate(lat=-8.0900, lon=-79.0100)),
        )
        network = SyntheticNetworkProvider(nodes, _sample_edges()).load_network()
        strategy = DijkstraStrategy()

        with pytest.raises(NoRouteFoundError):
            strategy.find_path(
                network, "A", "Z", OPERATIONAL_PROFILE, OptimizationCriterion.TIME
            )

        reachable = strategy.find_paths_from_source(
            network,
            "A",
            ("D", "Z", "D"),  # Repetir "D" no debe romper el resultado
            OPERATIONAL_PROFILE,
            OptimizationCriterion.TIME,
        )
        assert set(reachable.keys()) == {"D"}

    def test_unknown_nodes_raise_routing_engine_error(self) -> None:
        network = SyntheticNetworkProvider(_sample_nodes(), _sample_edges()).load_network()
        strategy = DijkstraStrategy()

        with pytest.raises(RoutingEngineError):
            strategy.find_path(
                network, "MISSING", "D", OPERATIONAL_PROFILE, OptimizationCriterion.DISTANCE
            )
        with pytest.raises(RoutingEngineError):
            strategy.find_path(
                network, "A", "MISSING", OPERATIONAL_PROFILE, OptimizationCriterion.DISTANCE
            )
        with pytest.raises(RoutingEngineError):
            strategy.find_paths_from_source(
                network,
                "A",
                ("D", "MISSING"),
                OPERATIONAL_PROFILE,
                OptimizationCriterion.DISTANCE,
            )


class TestAStarPlaceholder:
    def test_raises_not_implemented(self) -> None:
        network = SyntheticNetworkProvider(_sample_nodes(), _sample_edges()).load_network()
        strategy = AStarStrategy()

        with pytest.raises(NotImplementedError):
            strategy.find_path(
                network, "A", "D", OPERATIONAL_PROFILE, OptimizationCriterion.TIME
            )
        with pytest.raises(NotImplementedError):
            strategy.find_paths_from_source(
                network, "A", ("D",), OPERATIONAL_PROFILE, OptimizationCriterion.TIME
            )