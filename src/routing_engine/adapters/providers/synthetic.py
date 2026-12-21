from collections.abc import Sequence
from dataclasses import dataclass
import math

import networkx as nx

from routing_engine.application.ports import (
    EDGE_LENGTH_M,
    EDGE_NAME,
    EDGE_ROAD_TYPE,
    NODE_LAT,
    NODE_LON,
    NetworkProvider,
    RoadNetwork,
    SnapMatch,
    get_node_coordinate,
)
from routing_engine.domain.exceptions import RoutingEngineError
from routing_engine.domain.models import Coordinate, RoadType


@dataclass(frozen=True)
class SyntheticNode:
    # Nodo de prueba definido en memoria con coordenada real o ficticia
    node_id: str
    coordinate: Coordinate


@dataclass(frozen=True)
class SyntheticEdge:
    # Arista dirigida de prueba (admite calles paralelas y sentidos únicos)
    origin_id: str
    target_id: str
    length_m: float
    road_type: RoadType = RoadType.RESIDENTIAL
    name: str | None = None

    def __post_init__(self) -> None:
        length = float(self.length_m)
        if not math.isfinite(length) or length < 0.0:
            raise RoutingEngineError(
                f"Invalid synthetic edge length_m: {self.length_m!r}."
            )
        object.__setattr__(self, "length_m", length)


class SyntheticNetworkProvider(NetworkProvider):
    # Proveedor en memoria para pruebas unitarias rápidas sin internet ni archivos GIS

    def __init__(
        self,
        nodes: Sequence[SyntheticNode],
        edges: Sequence[SyntheticEdge],
    ) -> None:
        self._nodes = tuple(nodes)
        self._edges = tuple(edges)

    def load_network(self) -> RoadNetwork:
        network: RoadNetwork = nx.MultiDiGraph()

        for node in self._nodes:
            if node.node_id in network:
                raise RoutingEngineError(
                    f"Duplicate synthetic node_id: {node.node_id!r}."
                )
            network.add_node(
                node.node_id,
                **{
                    NODE_LAT: node.coordinate.lat,
                    NODE_LON: node.coordinate.lon,
                },
            )

        for edge in self._edges:
            if edge.origin_id not in network:
                raise RoutingEngineError(
                    f"Edge origin node not found: {edge.origin_id!r}."
                )
            if edge.target_id not in network:
                raise RoutingEngineError(
                    f"Edge target node not found: {edge.target_id!r}."
                )
            network.add_edge(
                edge.origin_id,
                edge.target_id,
                **{
                    EDGE_LENGTH_M: edge.length_m,
                    EDGE_ROAD_TYPE: edge.road_type,
                    EDGE_NAME: edge.name,
                },
            )

        return network

    def snap_points(
        self,
        network: RoadNetwork,
        coordinates: Sequence[Coordinate],
    ) -> tuple[SnapMatch, ...]:
        if network.number_of_nodes() == 0:
            raise RoutingEngineError("Cannot snap points on an empty road network.")

        nodes = [
            (str(node_id), get_node_coordinate(network, node_id))
            for node_id in network.nodes
        ]
        matches: list[SnapMatch] = []
        for coord in coordinates:
            best_id, best_coord, best_dist = min(
                ((nid, ncoord, coord.distance_to(ncoord)) for nid, ncoord in nodes),
                key=lambda item: item[2],
            )
            matches.append(
                SnapMatch(
                    internal_node_id=best_id,
                    snapped_coordinate=best_coord,
                    snap_distance_m=best_dist,
                )
            )
        return tuple(matches)