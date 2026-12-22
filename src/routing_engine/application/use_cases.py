import math
from collections.abc import Mapping

from routing_engine.application.ports import (
    NetworkProvider,
    RoadNetwork,
    RouteStrategy,
    get_node_coordinate,
)
from routing_engine.domain.exceptions import (
    InvalidMatrixInputError,
    NoRouteFoundError,
    RoutingEngineError,
)
from routing_engine.domain.models import (
    Coordinate,
    OptimizationCriterion,
    PointId,
    Route,
    RoutingMatrix,
    SnapReport,
)
from routing_engine.domain.profiles import SpeedProfile


class CalculateRoute:
    # Caso de uso: ajusta dos coordenadas y delega la búsqueda óptima a la estrategia activa

    def __init__(self, network: RoadNetwork, provider: NetworkProvider) -> None:
        self._network = network
        self._provider = provider

    def execute(
        self,
        origin: Coordinate,
        destination: Coordinate,
        criterion: OptimizationCriterion,
        strategy: RouteStrategy,
        profile: SpeedProfile,
    ) -> Route:
        snaps = self._provider.snap_points(self._network, (origin, destination))
        if len(snaps) != 2:
            raise RoutingEngineError(
                f"Expected 2 snap matches for route calculation, got {len(snaps)}."
            )

        origin_snap, dest_snap = snaps

        # Si ambos puntos caen en la misma intersección, el costo sobre la red es cero
        if origin_snap.internal_node_id == dest_snap.internal_node_id:
            return Route(
                origin=origin,
                destination=destination,
                criterion=criterion,
                distance_m=0.0,
                travel_time_min=0.0,
                coordinates=(origin_snap.snapped_coordinate,),
                origin_snap_m=origin_snap.snap_distance_m,
                destination_snap_m=dest_snap.snap_distance_m,
            )

        path = strategy.find_path(
            network=self._network,
            origin_node_id=origin_snap.internal_node_id,
            destination_node_id=dest_snap.internal_node_id,
            profile=profile,
            criterion=criterion,
        )
        coordinates = tuple(
            get_node_coordinate(self._network, node_id) for node_id in path.node_ids
        )

        return Route(
            origin=origin,
            destination=destination,
            criterion=criterion,
            distance_m=path.distance_m,
            travel_time_min=path.travel_time_min,
            coordinates=coordinates,
            origin_snap_m=origin_snap.snap_distance_m,
            destination_snap_m=dest_snap.snap_distance_m,
        )


class GenerateMatrices:
    # Caso de uso: genera matrices de distancia y tiempo medidas sobre el MISMO camino óptimo

    def __init__(self, network: RoadNetwork, provider: NetworkProvider) -> None:
        self._network = network
        self._provider = provider

    def execute(
        self,
        points: Mapping[PointId, Coordinate],
        criterion: OptimizationCriterion,
        strategy: RouteStrategy,
        profile: SpeedProfile,
    ) -> RoutingMatrix:
        if not points:
            raise InvalidMatrixInputError(
                "At least one point is required to build matrices."
            )

        point_ids = tuple(points.keys())
        input_coords = tuple(points.values())

        # Ajuste único vectorizado para todos los puntos
        snaps = self._provider.snap_points(self._network, input_coords)
        if len(snaps) != len(point_ids):
            raise RoutingEngineError(
                f"Expected {len(point_ids)} snap matches, got {len(snaps)}."
            )

        snap_reports = tuple(
            SnapReport(
                point_id=pid,
                input_coordinate=coord,
                snapped_coordinate=snap.snapped_coordinate,
                snap_distance_m=snap.snap_distance_m,
                internal_node_id=snap.internal_node_id,
            )
            for pid, coord, snap in zip(point_ids, input_coords, snaps)
        )

        node_ids = tuple(snap.internal_node_id for snap in snaps)
        # Evita correr Dijkstra dos veces si dos puntos distintos comparten esquina
        unique_nodes = tuple(dict.fromkeys(node_ids))

        for node_id in unique_nodes:
            if self._network.in_degree(node_id) == 0 and self._network.out_degree(node_id) == 0:
                point_id = point_ids[node_ids.index(node_id)]
                raise NoRouteFoundError(
                    f"Point {point_id!r} is completely disconnected from the network."
                )

        paths_by_origin = {
            origin_node: strategy.find_paths_from_source(
                network=self._network,
                origin_node_id=origin_node,
                target_node_ids=unique_nodes,
                profile=profile,
                criterion=criterion,
            )
            for origin_node in unique_nodes
        }

        dist_rows: list[tuple[float, ...]] = []
        time_rows: list[tuple[float, ...]] = []
        reachable_rows: list[tuple[bool, ...]] = []

        for i, src_id in enumerate(point_ids):
            src_node = node_ids[i]
            reachable = paths_by_origin[src_node]
            d_row: list[float] = []
            t_row: list[float] = []
            reachable_row: list[bool] = []

            for j, dst_id in enumerate(point_ids):
                dst_node = node_ids[j]
                if i == j or src_node == dst_node:
                    d_row.append(0.0)
                    t_row.append(0.0)
                    reachable_row.append(True)
                    continue

                path = reachable.get(dst_node)
                if path is None:
                    d_row.append(math.inf)
                    t_row.append(math.inf)
                    reachable_row.append(False)
                else:
                    d_row.append(path.distance_m)
                    t_row.append(path.travel_time_min)
                    reachable_row.append(True)

            dist_rows.append(tuple(d_row))
            time_rows.append(tuple(t_row))
            reachable_rows.append(tuple(reachable_row))

        return RoutingMatrix(
            criterion=criterion,
            point_ids=point_ids,
            distance_m=tuple(dist_rows),
            travel_time_min=tuple(time_rows),
            snap_reports=snap_reports,
            reachable=tuple(reachable_rows),
        )