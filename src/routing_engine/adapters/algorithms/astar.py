from collections.abc import Sequence

from routing_engine.application.ports import PathResult, RoadNetwork, RouteStrategy
from routing_engine.domain.models import OptimizationCriterion
from routing_engine.domain.profiles import SpeedProfile


class AStarStrategy(RouteStrategy):
    # Reservado para A* (v0.2.0): usará nx.astar_path y Coordinate.distance_to del dominio

    def find_path(
        self,
        network: RoadNetwork,
        origin_node_id: str,
        destination_node_id: str,
        profile: SpeedProfile,
        criterion: OptimizationCriterion,
    ) -> PathResult:
        raise NotImplementedError("A* will be implemented after validating Dijkstra.")

    def find_paths_from_source(
        self,
        network: RoadNetwork,
        origin_node_id: str,
        target_node_ids: Sequence[str],
        profile: SpeedProfile,
        criterion: OptimizationCriterion,
    ) -> dict[str, PathResult]:
        raise NotImplementedError(
            "For one-to-many matrices, use DijkstraStrategy."
        )