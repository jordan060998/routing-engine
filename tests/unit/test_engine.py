import ast
import math
from pathlib import Path

import pytest

import routing_engine
from routing_engine import (
    MAX_LEGAL_PROFILE,
    OPERATIONAL_PROFILE,
    Coordinate,
    DijkstraStrategy,
    InvalidMatrixInputError,
    NoRouteFoundError,
    OptimizationCriterion,
    RoadType,
    RoutingEngine,
    SyntheticEdge,
    SyntheticNetworkProvider,
    SyntheticNode,
)


def _build_engine() -> tuple[RoutingEngine, dict[str, Coordinate]]:
    coords = {
        "A": Coordinate(lat=-8.0800, lon=-79.0000),
        "B": Coordinate(lat=-8.0800, lon=-79.0020),
        "C": Coordinate(lat=-8.0820, lon=-79.0020),
        "D": Coordinate(lat=-8.0820, lon=-79.0000),
    }
    nodes = tuple(SyntheticNode(nid, coord) for nid, coord in coords.items())
    edges = (
        SyntheticEdge("A", "D", length_m=400.0, road_type=RoadType.RESIDENTIAL),
        SyntheticEdge("A", "B", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("B", "C", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("C", "D", length_m=200.0, road_type=RoadType.PRIMARY),
        SyntheticEdge("D", "A", length_m=500.0, road_type=RoadType.SECONDARY),
    )
    engine = RoutingEngine(
        provider=SyntheticNetworkProvider(nodes, edges),
        strategy=DijkstraStrategy(),
        profile=OPERATIONAL_PROFILE,
    )
    return engine, coords


def _collect_imports(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imports.add(node.module)
    return imports


def _violates(module_name: str, forbidden_prefixes: tuple[str, ...]) -> bool:
    return any(
        module_name == prefix or module_name.startswith(f"{prefix}.")
        for prefix in forbidden_prefixes
    )


class TestRoutingEngine:
    def test_shortest_and_fastest_routes_satisfy_optimality_bounds(self) -> None:
        engine, coords = _build_engine()

        shortest = engine.shortest_route(coords["A"], coords["D"])
        fastest = engine.fastest_route(coords["A"], coords["D"])

        assert shortest.criterion == OptimizationCriterion.DISTANCE
        assert fastest.criterion == OptimizationCriterion.TIME
        assert shortest.distance_m <= fastest.distance_m
        assert fastest.travel_time_min <= shortest.travel_time_min
        assert shortest.distance_m == pytest.approx(400.0)
        assert fastest.travel_time_min == pytest.approx(1.2)

    def test_route_through_uses_criterion_and_joins_consecutive_routes(self) -> None:
        engine, coords = _build_engine()
        ordered_points = (coords["A"], coords["D"], coords["B"])

        shortest = engine.route_through(
            ordered_points,
            criterion=OptimizationCriterion.DISTANCE,
        )
        fastest = engine.route_through(
            ordered_points,
            criterion=OptimizationCriterion.TIME,
        )

        assert shortest.coordinates == (
            coords["A"],
            coords["D"],
            coords["A"],
            coords["B"],
        )
        assert fastest.coordinates == (
            coords["A"],
            coords["B"],
            coords["C"],
            coords["D"],
            coords["A"],
            coords["B"],
        )
        assert shortest.origin == coords["A"]
        assert shortest.destination == coords["B"]
        assert shortest.criterion == OptimizationCriterion.DISTANCE
        assert shortest.distance_m == pytest.approx(1100.0)
        assert shortest.travel_time_min == pytest.approx(
            engine.shortest_route(coords["A"], coords["D"]).travel_time_min
            + engine.shortest_route(coords["D"], coords["B"]).travel_time_min
        )
        assert fastest.criterion == OptimizationCriterion.TIME
        assert fastest.distance_m == pytest.approx(1300.0)
        assert fastest.travel_time_min == pytest.approx(
            engine.fastest_route(coords["A"], coords["D"]).travel_time_min
            + engine.fastest_route(coords["D"], coords["B"]).travel_time_min
        )

    def test_route_through_requires_at_least_two_points(self) -> None:
        engine, coords = _build_engine()

        with pytest.raises(ValueError, match="At least two points"):
            engine.route_through(
                (coords["A"],),
                criterion=OptimizationCriterion.DISTANCE,
            )

    def test_same_snapped_node_returns_zero_cost_route(self) -> None:
        engine, coords = _build_engine()
        near_a = Coordinate(lat=-8.08005, lon=-79.00005)

        route = engine.shortest_route(coords["A"], near_a)

        assert route.distance_m == 0.0
        assert route.travel_time_min == 0.0
        assert route.node_count == 1
        assert route.origin_snap_m == pytest.approx(0.0)
        assert route.destination_snap_m > 0.0

    def test_switching_profile_updates_times_without_reloading_network(self) -> None:
        engine, coords = _build_engine()
        original_network = engine.network

        assert engine.fastest_route(coords["A"], coords["D"]).travel_time_min == pytest.approx(
            1.2
        )

        # Con MAX_LEGAL_PROFILE: A -> B -> C -> D (600 m a 50 km/h) = 0.72 min
        engine.profile = MAX_LEGAL_PROFILE
        assert engine.network is original_network
        assert engine.fastest_route(coords["A"], coords["D"]).travel_time_min == pytest.approx(
            0.72
        )

    def test_matrices_are_consistent_with_point_to_point_routes(self) -> None:
        engine, coords = _build_engine()
        points = {0: coords["A"], 1: coords["B"], 2: coords["C"], 3: coords["D"]}

        dist_mat = engine.distance_matrices(points)
        time_mat = engine.time_matrices(points)

        assert dist_mat.point_ids == (0, 1, 2, 3)
        assert len(dist_mat.snap_reports) == 4

        for src in points:
            assert dist_mat.get_distance(src, src) == 0.0
            assert time_mat.get_time(src, src) == 0.0
            for dst in points:
                if src == dst:
                    continue
                shortest = engine.shortest_route(points[src], points[dst])
                fastest = engine.fastest_route(points[src], points[dst])

                assert dist_mat.get_distance(src, dst) == pytest.approx(shortest.distance_m)
                assert dist_mat.get_time(src, dst) == pytest.approx(shortest.travel_time_min)
                assert time_mat.get_distance(src, dst) == pytest.approx(fastest.distance_m)
                assert time_mat.get_time(src, dst) == pytest.approx(fastest.travel_time_min)
                assert dist_mat.get_distance(src, dst) <= time_mat.get_distance(src, dst)
                assert time_mat.get_time(src, dst) <= dist_mat.get_time(src, dst)

    def test_duplicate_snapped_points_produce_zero_between_them(self) -> None:
        engine, coords = _build_engine()
        points = {
            "p1": coords["A"],
            "p2": Coordinate(lat=-8.08005, lon=-79.00005),
            "p3": coords["D"],
        }

        matrix = engine.time_matrices(points)
        assert matrix.get_distance("p1", "p2") == 0.0
        assert matrix.get_time("p1", "p2") == 0.0
        assert len(matrix.snap_reports) == 3

        reports_by_id = {report.point_id: report for report in matrix.snap_reports}
        assert (
            reports_by_id["p1"].internal_node_id
            == reports_by_id["p2"].internal_node_id
        )
        assert reports_by_id["p2"].snap_distance_m > 0.0

    def test_matrix_validation_and_disconnected_errors(self) -> None:
        engine, _ = _build_engine()
        with pytest.raises(InvalidMatrixInputError):
            engine.distance_matrices({})

        disconnected_engine = RoutingEngine(
            provider=SyntheticNetworkProvider(
                nodes=(
                    SyntheticNode("A", Coordinate(lat=-8.080, lon=-79.000)),
                    SyntheticNode("B", Coordinate(lat=-8.081, lon=-79.001)),
                ),
                edges=(SyntheticEdge("A", "B", length_m=100.0),),
            ),
            strategy=DijkstraStrategy(),
        )
        matrix = disconnected_engine.time_matrices(
            {
                0: Coordinate(lat=-8.080, lon=-79.000),
                1: Coordinate(lat=-8.081, lon=-79.001),
            }
        )
        assert matrix.is_reachable(0, 1)
        assert not matrix.is_reachable(1, 0)
        assert matrix.get_distance(1, 0) == math.inf
        assert matrix.get_time(1, 0) == math.inf

    def test_completely_disconnected_point_raises(self) -> None:
        disconnected_engine = RoutingEngine(
            provider=SyntheticNetworkProvider(
                nodes=(
                    SyntheticNode("A", Coordinate(lat=-8.080, lon=-79.000)),
                    SyntheticNode("Z", Coordinate(lat=-8.090, lon=-79.010)),
                ),
                edges=(),
            ),
            strategy=DijkstraStrategy(),
        )
        with pytest.raises(NoRouteFoundError):
            disconnected_engine.time_matrices(
                {
                    "A": Coordinate(lat=-8.080, lon=-79.000),
                    "Z": Coordinate(lat=-8.090, lon=-79.010),
                }
            )


class TestArchitectureBoundaries:
    def test_hexagonal_dependency_rules(self) -> None:
        # Verifica automáticamente que ninguna capa importe dependencias prohibidas
        pkg_root = Path(routing_engine.__file__).parent
        rules = {
            "domain": (
                "routing_engine.application",
                "routing_engine.adapters",
                "networkx",
                "osmnx",
                "geopandas",
                "pandas",
            ),
            "application": (
                "routing_engine.adapters",
                "osmnx",
                "geopandas",
                "pandas",
            ),
            "adapters/providers": ("routing_engine.adapters.algorithms",),
            "adapters/algorithms": ("routing_engine.adapters.providers",),
        }

        violations: list[str] = []
        for rel_dir, forbidden in rules.items():
            for py_file in (pkg_root / rel_dir).rglob("*.py"):
                for imported in _collect_imports(py_file):
                    if _violates(imported, forbidden):
                        violations.append(
                            f"{py_file.relative_to(pkg_root)} -> {imported}"
                        )

        assert not violations, f"Architecture violations found: {violations}"