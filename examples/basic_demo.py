# Demostración mínima del motor sin internet ni dependencias GIS adicionales
from routing_engine import (
    MAX_LEGAL_PROFILE,
    OPERATIONAL_PROFILE,
    Coordinate,
    DijkstraStrategy,
    RoadType,
    RoutingEngine,
    SyntheticEdge,
    SyntheticNetworkProvider,
    SyntheticNode,
)


def main() -> None:
    points = {
        "A": Coordinate(lat=-8.0800, lon=-79.0000),
        "B": Coordinate(lat=-8.0800, lon=-79.0020),
        "C": Coordinate(lat=-8.0820, lon=-79.0020),
        "D": Coordinate(lat=-8.0820, lon=-79.0000),
    }

    provider = SyntheticNetworkProvider(
        nodes=[SyntheticNode(pid, coord) for pid, coord in points.items()],
        edges=[
            SyntheticEdge("A", "D", length_m=400.0, road_type=RoadType.RESIDENTIAL),
            SyntheticEdge("A", "B", length_m=200.0, road_type=RoadType.PRIMARY),
            SyntheticEdge("B", "C", length_m=200.0, road_type=RoadType.PRIMARY),
            SyntheticEdge("C", "D", length_m=200.0, road_type=RoadType.PRIMARY),
            SyntheticEdge("D", "A", length_m=500.0, road_type=RoadType.SECONDARY),
        ],
    )

    engine = RoutingEngine(
        provider=provider,
        strategy=DijkstraStrategy(),
        profile=OPERATIONAL_PROFILE,
    )

    shortest = engine.shortest_route(points["A"], points["D"])
    fastest = engine.fastest_route(points["A"], points["D"])
    print(f"Shortest (operational): {shortest.distance_m:.1f} m | {shortest.travel_time_min:.2f} min")
    print(f"Fastest  (operational): {fastest.distance_m:.1f} m | {fastest.travel_time_min:.2f} min")

    # Cambia el perfil de velocidades sin recargar la red
    engine.profile = MAX_LEGAL_PROFILE
    fastest_legal = engine.fastest_route(points["A"], points["D"])
    print(f"Fastest  (max_legal)  : {fastest_legal.distance_m:.1f} m | {fastest_legal.travel_time_min:.2f} min")

    matrix = engine.time_matrices(points)
    print(f"Matrix A -> D (time-optimal): {matrix.get_distance('A', 'D'):.1f} m | {matrix.get_time('A', 'D'):.2f} min")


if __name__ == "__main__":
    main()