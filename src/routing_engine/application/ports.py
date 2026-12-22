from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
import math
from typing import Any, TypeAlias

import networkx as nx

from routing_engine.domain.exceptions import RoutingEngineError
from routing_engine.domain.models import (
    Coordinate,
    OptimizationCriterion,
    PointId,
    RoadType,
    Route,
    RoutingMatrix,
    Segment,
)
from routing_engine.domain.profiles import SpeedProfile


# =========================================================
# 1. CONTRATO DEL GRAFO (NetworkX con atributos neutros)
# =========================================================

# Grafo dirigido que admite calles o carriles paralelos
RoadNetwork: TypeAlias = nx.MultiDiGraph

# Firma de la función de peso que recibe NetworkX para aristas paralelas en MultiDiGraph
WeightFunction: TypeAlias = Callable[[str, str, Mapping[Any, Mapping[str, Any]]], float]

# Claves estándar que todo NetworkProvider debe respetar (sin "osmid" ni "highway")
NODE_LAT = "lat"
NODE_LON = "lon"
EDGE_LENGTH_M = "length_m"
EDGE_ROAD_TYPE = "road_type"
EDGE_NAME = "name"


@dataclass(frozen=True)
class SnapMatch:
    # Resultado espacial de ajustar una coordenada al nodo vial conectado más cercano
    internal_node_id: str
    snapped_coordinate: Coordinate
    snap_distance_m: float

    def __post_init__(self) -> None:
        dist = float(self.snap_distance_m)
        if not math.isfinite(dist) or dist < 0.0:
            raise RoutingEngineError(
                f"Invalid snap_distance_m: {self.snap_distance_m!r}. "
                "Must be finite and non-negative."
            )
        object.__setattr__(self, "snap_distance_m", dist)


@dataclass(frozen=True)
class PathResult:
    # Resultado interno de un camino: guarda cada Segment exacto para evitar ambigüedad
    node_ids: tuple[str, ...]
    segments: tuple[Segment, ...]
    distance_m: float
    travel_time_min: float

    def __post_init__(self) -> None:
        if not self.node_ids:
            raise RoutingEngineError("PathResult.node_ids cannot be empty.")
        if len(self.segments) != len(self.node_ids) - 1:
            raise RoutingEngineError(
                "PathResult.segments length must equal len(node_ids) - 1."
            )
        if not math.isfinite(self.distance_m) or self.distance_m < 0.0:
            raise RoutingEngineError(f"Invalid PathResult distance_m: {self.distance_m!r}")
        if not math.isfinite(self.travel_time_min) or self.travel_time_min < 0.0:
            raise RoutingEngineError(
                f"Invalid PathResult travel_time_min: {self.travel_time_min!r}"
            )


def _get_edge_length_m(edge_data: Mapping[str, Any]) -> float:
    # Obtiene y valida que la longitud del tramo sea finita y no negativa
    try:
        length_m = float(edge_data[EDGE_LENGTH_M])
    except KeyError as exc:
        raise RoutingEngineError(
            f"Edge is missing required attribute '{EDGE_LENGTH_M}'."
        ) from exc

    if not math.isfinite(length_m) or length_m < 0.0:
        raise RoutingEngineError(f"Invalid edge length_m: {length_m!r}")
    return length_m


def get_node_coordinate(network: RoadNetwork, node_id: str) -> Coordinate:
    # Lee la coordenada normalizada de un nodo dentro del grafo
    try:
        data = network.nodes[node_id]
        return Coordinate(lat=float(data[NODE_LAT]), lon=float(data[NODE_LON]))
    except KeyError as exc:
        raise RoutingEngineError(f"Node or coordinates not found: {node_id!r}") from exc


def edge_travel_time_min(edge_data: Mapping[str, Any], profile: SpeedProfile) -> float:
    # Convierte metros y km/h a minutos: (length_m / 1000) / speed_kph * 60
    length_m = _get_edge_length_m(edge_data)
    road_type = edge_data.get(EDGE_ROAD_TYPE, RoadType.OTHER)
    return (length_m * 0.06) / profile.speed_for(road_type)


def edge_cost(
    edge_data: Mapping[str, Any],
    profile: SpeedProfile,
    criterion: OptimizationCriterion,
) -> float:
    # Peso no negativo usado por Dijkstra o A* según el criterio seleccionado
    if criterion == OptimizationCriterion.DISTANCE:
        return _get_edge_length_m(edge_data)
    if criterion == OptimizationCriterion.TIME:
        return edge_travel_time_min(edge_data, profile)
    raise RoutingEngineError(f"Unsupported optimization criterion: {criterion!r}")


def make_weight_function(
    profile: SpeedProfile,
    criterion: OptimizationCriterion,
) -> WeightFunction:
    # En MultiDiGraph, NetworkX pasa {clave: atributos}; elegimos la mejor arista paralela
    def weight(_u: str, _v: str, edge_dict: Mapping[Any, Mapping[str, Any]]) -> float:
        return min(edge_cost(attr, profile, criterion) for attr in edge_dict.values())

    return weight


def build_path_result(
    network: RoadNetwork,
    node_ids: Sequence[str],
    profile: SpeedProfile,
    criterion: OptimizationCriterion,
) -> PathResult:
    # Reconstruye los tramos exactos eligiendo la misma arista paralela que minimizó el peso
    segments: list[Segment] = []
    total_dist_m = 0.0
    total_time_min = 0.0

    for u, v in zip(node_ids[:-1], node_ids[1:]):
        parallel_edges = network.get_edge_data(u, v)
        if not parallel_edges:
            raise RoutingEngineError(f"Missing directed edge between {u!r} and {v!r}.")

        best_attr = min(
            parallel_edges.values(),
            key=lambda attr: edge_cost(attr, profile, criterion),
        )
        dist_m = _get_edge_length_m(best_attr)
        time_min = edge_travel_time_min(best_attr, profile)
        segments.append(
            Segment(
                distance_m=dist_m,
                travel_time_min=time_min,
                road_type=best_attr.get(EDGE_ROAD_TYPE, RoadType.OTHER),
                name=best_attr.get(EDGE_NAME),
            )
        )
        total_dist_m += dist_m
        total_time_min += time_min

    return PathResult(
        node_ids=tuple(node_ids),
        segments=tuple(segments),
        distance_m=total_dist_m,
        travel_time_min=total_time_min,
    )


# =========================================================
# 2. PUERTOS (contratos de entrada y salida)
# =========================================================

class RoutingService(ABC):
    # Puerto de entrada: contrato público común para motores internos o APIs externas

    @abstractmethod
    def shortest_route(self, origin: Coordinate, destination: Coordinate) -> Route:
        """Return the optimal route minimizing distance (m) with its real travel time."""

    @abstractmethod
    def fastest_route(self, origin: Coordinate, destination: Coordinate) -> Route:
        """Return the optimal route minimizing travel time (min) with its real distance."""

    @abstractmethod
    def route_through(
        self,
        points: Sequence[Coordinate],
        criterion: OptimizationCriterion,
    ) -> Route:
        """Return the route through points in the given order."""

    @abstractmethod
    def distance_matrices(self, points: Mapping[PointId, Coordinate]) -> RoutingMatrix:
        """Return consistent distance and time matrices over shortest paths."""

    @abstractmethod
    def time_matrices(self, points: Mapping[PointId, Coordinate]) -> RoutingMatrix:
        """Return consistent distance and time matrices over fastest paths."""


class NetworkProvider(ABC):
    # Puerto de salida: abstrae la fuente de la red vial (OSM, sintética, GIS oficial...)

    @abstractmethod
    def load_network(self) -> RoadNetwork:
        """Load and return a normalized nx.MultiDiGraph with standard attribute keys."""

    @abstractmethod
    def snap_points(
        self,
        network: RoadNetwork,
        coordinates: Sequence[Coordinate],
    ) -> tuple[SnapMatch, ...]:
        """Snap each input coordinate to the nearest node in the network (preserving order)."""


class RouteStrategy(ABC):
    # Puerto de salida: abstrae el algoritmo de camino mínimo (Dijkstra hoy, A* después)

    @abstractmethod
    def find_path(
        self,
        network: RoadNetwork,
        origin_node_id: str,
        destination_node_id: str,
        profile: SpeedProfile,
        criterion: OptimizationCriterion,
    ) -> PathResult:
        """Compute the optimal directed path between two network nodes."""

    @abstractmethod
    def find_paths_from_source(
        self,
        network: RoadNetwork,
        origin_node_id: str,
        target_node_ids: Sequence[str],
        profile: SpeedProfile,
        criterion: OptimizationCriterion,
    ) -> dict[str, PathResult]:
        """Compute optimal directed paths from one origin to all reachable target nodes."""