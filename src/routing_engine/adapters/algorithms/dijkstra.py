from collections.abc import Sequence

import networkx as nx

from routing_engine.application.ports import (
    PathResult,
    RoadNetwork,
    RouteStrategy,
    build_path_result,
    make_weight_function,
)
from routing_engine.domain.exceptions import NoRouteFoundError, RoutingEngineError
from routing_engine.domain.models import OptimizationCriterion
from routing_engine.domain.profiles import SpeedProfile


class DijkstraStrategy(RouteStrategy):
    # Implementación exacta apoyada en NetworkX sobre grafo dirigido (MultiDiGraph)

    def find_path(
        self,
        network: RoadNetwork,
        origin_node_id: str,
        destination_node_id: str,
        profile: SpeedProfile,
        criterion: OptimizationCriterion,
    ) -> PathResult:
        # Validación explícita para evitar diferencias de excepción entre versiones de NetworkX
        if origin_node_id not in network:
            raise RoutingEngineError(f"Origin node not found in network: {origin_node_id!r}")
        if destination_node_id not in network:
            raise RoutingEngineError(
                f"Destination node not found in network: {destination_node_id!r}"
            )

        weight_fn = make_weight_function(profile, criterion)
        try:
            _, node_ids = nx.single_source_dijkstra(
                network,
                source=origin_node_id,
                target=destination_node_id,
                weight=weight_fn,
            )
        except nx.NetworkXNoPath as exc:
            raise NoRouteFoundError(
                f"No valid directed route from {origin_node_id!r} to {destination_node_id!r}."
            ) from exc

        return build_path_result(network, node_ids, profile, criterion)

    def find_paths_from_source(
        self,
        network: RoadNetwork,
        origin_node_id: str,
        target_node_ids: Sequence[str],
        profile: SpeedProfile,
        criterion: OptimizationCriterion,
    ) -> dict[str, PathResult]:
        if origin_node_id not in network:
            raise RoutingEngineError(f"Origin node not found in network: {origin_node_id!r}")

        weight_fn = make_weight_function(profile, criterion)
        # Una sola pasada calcula los caminos óptimos hacia todo el grafo alcanzable
        _, paths_by_target = nx.single_source_dijkstra(
            network,
            source=origin_node_id,
            weight=weight_fn,
        )

        results: dict[str, PathResult] = {}
        # dict.fromkeys evita reconstruir dos veces si target_node_ids contiene repetidos
        for target_id in dict.fromkeys(target_node_ids):
            if target_id not in network:
                raise RoutingEngineError(
                    f"Target node not found in network: {target_id!r}"
                )
            node_ids = paths_by_target.get(target_id)
            if node_ids is not None:
                results[target_id] = build_path_result(
                    network, node_ids, profile, criterion
                )
        return results