from collections.abc import Sequence
import math
from pathlib import Path
from typing import Any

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

# Mapeo interno exclusivo de OpenStreetMap hacia RoadType (no se exporta fuera del adaptador)
_OSM_HIGHWAY_MAP: dict[str, RoadType] = {
    "motorway": RoadType.PRIMARY,
    "motorway_link": RoadType.PRIMARY_LINK,
    "trunk": RoadType.PRIMARY,
    "trunk_link": RoadType.PRIMARY_LINK,
    "primary": RoadType.PRIMARY,
    "primary_link": RoadType.PRIMARY_LINK,
    "secondary": RoadType.SECONDARY,
    "secondary_link": RoadType.SECONDARY_LINK,
    "tertiary": RoadType.TERTIARY,
    "tertiary_link": RoadType.TERTIARY_LINK,
    "residential": RoadType.RESIDENTIAL,
    "living_street": RoadType.RESIDENTIAL,
    "unclassified": RoadType.UNCLASSIFIED,
    "service": RoadType.UNCLASSIFIED,
}

# Prioridad conservadora cuando OSM fusiona múltiples etiquetas en una sola arista
_ROAD_TYPE_PRIORITY: dict[RoadType, int] = {
    RoadType.OTHER: 0,
    RoadType.UNCLASSIFIED: 1,
    RoadType.RESIDENTIAL: 2,
    RoadType.TERTIARY_LINK: 3,
    RoadType.TERTIARY: 4,
    RoadType.SECONDARY_LINK: 5,
    RoadType.SECONDARY: 6,
    RoadType.PRIMARY_LINK: 7,
    RoadType.PRIMARY: 8,
}


def _map_osm_highway(raw_highway: Any) -> RoadType:
    # Traduce el atributo 'highway' de OSM al enum neutro RoadType
    if isinstance(raw_highway, str):
        return _OSM_HIGHWAY_MAP.get(raw_highway.strip().lower(), RoadType.OTHER)

    if isinstance(raw_highway, (list, tuple, set)):
        mapped = [
            _OSM_HIGHWAY_MAP.get(item.strip().lower(), RoadType.OTHER)
            for item in raw_highway
            if isinstance(item, str)
        ]
        if mapped:
            return min(mapped, key=lambda rt: _ROAD_TYPE_PRIORITY[rt])

    return RoadType.OTHER


def _normalize_name(raw_name: Any) -> str | None:
    # Limpia nombres ausentes, NaN de GeoPandas/GraphML o listas fusionadas
    if raw_name is None:
        return None
    if isinstance(raw_name, float):
        if math.isnan(raw_name):
            return None
        return str(raw_name).strip() or None
    if isinstance(raw_name, str):
        cleaned = raw_name.strip()
        return cleaned or None
    if isinstance(raw_name, (list, tuple, set)):
        parts: list[str] = []
        for item in raw_name:
            normalized = _normalize_name(item)
            if normalized and normalized not in parts:
                parts.append(normalized)
        return " / ".join(parts) if parts else None
    cleaned = str(raw_name).strip()
    return cleaned or None


def _import_osm_dependencies() -> tuple[Any, Any]:
    # Importación diferida para que el núcleo funcione sin instalar el extra [osm]
    try:
        import geopandas as gpd
        import osmnx as ox
    except ImportError as exc:
        raise ImportError(
            'OSM dependencies are missing. Install with: pip install "routing-engine[osm]"'
        ) from exc
    return gpd, ox


class OSMNetworkProvider(NetworkProvider):
    # Adaptador de OpenStreetMap: construye desde GeoJSON o lee caché congelada .graphml

    def __init__(
        self,
        geojson_path: str | Path | None = None,
        cache_path: str | Path | None = None,
        network_type: str = "drive",
        strongly_connected_only: bool = True,
    ) -> None:
        if geojson_path is None and cache_path is None:
            raise ValueError(
                "At least one of 'geojson_path' or 'cache_path' must be provided."
            )
        self._geojson_path = Path(geojson_path) if geojson_path is not None else None
        self._cache_path = Path(cache_path) if cache_path is not None else None
        self._network_type = network_type
        self._strongly_connected_only = strongly_connected_only

    def _keep_largest_component(self, raw_graph: nx.MultiDiGraph) -> nx.MultiDiGraph:
        # Conserva la componente fuertemente conexa mayor para garantizar ida y vuelta legal
        if raw_graph.number_of_nodes() == 0:
            raise RoutingEngineError("Loaded OSM road network is empty.")
        if nx.is_strongly_connected(raw_graph):
            return raw_graph
        largest = max(nx.strongly_connected_components(raw_graph), key=len)
        return raw_graph.subgraph(largest).copy()

    def _load_from_cache(self, ox: Any) -> nx.MultiDiGraph:
        # Lee exactamente el grafo congelado en disco sin mutarlo silenciosamente
        assert self._cache_path is not None
        raw_graph: nx.MultiDiGraph = ox.load_graphml(str(self._cache_path))
        if raw_graph.number_of_nodes() == 0:
            raise RoutingEngineError(
                f"Cached OSM road network is empty: {self._cache_path}"
            )
        return raw_graph

    def _build_from_geojson(self, gpd: Any, ox: Any) -> nx.MultiDiGraph:
        # Descarga la red dentro del polígono, la filtra (opcional) y la persiste en caché
        if self._geojson_path is None:
            raise FileNotFoundError(
                f"Cache file not found ({self._cache_path}) and no geojson_path provided."
            )
        if not self._geojson_path.exists():
            raise FileNotFoundError(f"GeoJSON boundary not found: {self._geojson_path}")

        gdf = gpd.read_file(str(self._geojson_path))
        if gdf.empty:
            raise RoutingEngineError(
                f"GeoJSON boundary contains no geometries: {self._geojson_path}"
            )

        # Si el archivo no declara CRS se asume WGS84 (RFC 7946); si lo declara se reproyecta
        gdf = gdf.set_crs("EPSG:4326") if gdf.crs is None else gdf.to_crs("EPSG:4326")

        polygon = gdf.union_all() if hasattr(gdf, "union_all") else gdf.unary_union
        raw_graph: nx.MultiDiGraph = ox.graph_from_polygon(
            polygon,
            network_type=self._network_type,
            truncate_by_edge=True,
        )
        if raw_graph.number_of_nodes() == 0:
            raise RoutingEngineError("Downloaded OSM road network is empty.")

        if self._strongly_connected_only:
            raw_graph = self._keep_largest_component(raw_graph)

        if self._cache_path is not None:
            self._cache_path.parent.mkdir(parents=True, exist_ok=True)
            ox.save_graphml(raw_graph, str(self._cache_path))

        return raw_graph

    def _normalize_graph(self, raw_graph: nx.MultiDiGraph) -> RoadNetwork:
        # Traduce atributos propios de OSM ('x', 'y', 'length', 'highway') al contrato neutro
        network: RoadNetwork = nx.MultiDiGraph()

        for node_id, data in raw_graph.nodes(data=True):
            try:
                lat = float(data["y"])
                lon = float(data["x"])
            except (KeyError, TypeError, ValueError) as exc:
                raise RoutingEngineError(
                    f"OSM node {node_id!r} has missing or invalid 'x'/'y' coordinates."
                ) from exc
            network.add_node(str(node_id), **{NODE_LAT: lat, NODE_LON: lon})

        for u, v, key, data in raw_graph.edges(keys=True, data=True):
            try:
                length_m = float(data["length"])
            except (KeyError, TypeError, ValueError) as exc:
                raise RoutingEngineError(
                    f"OSM edge ({u!r}, {v!r}, {key!r}) has missing or invalid 'length'."
                ) from exc
            if not math.isfinite(length_m) or length_m < 0.0:
                raise RoutingEngineError(
                    f"Invalid OSM edge length on ({u!r}, {v!r}): {length_m!r}."
                )

            network.add_edge(
                str(u),
                str(v),
                key=key,
                **{
                    EDGE_LENGTH_M: length_m,
                    EDGE_ROAD_TYPE: _map_osm_highway(data.get("highway")),
                    EDGE_NAME: _normalize_name(data.get("name")),
                },
            )

        return network

    def load_network(self) -> RoadNetwork:
        gpd, ox = _import_osm_dependencies()
        if self._cache_path is not None and self._cache_path.exists():
            raw_graph = self._load_from_cache(ox)
        else:
            raw_graph = self._build_from_geojson(gpd, ox)
        return self._normalize_graph(raw_graph)

    def snap_points(
        self,
        network: RoadNetwork,
        coordinates: Sequence[Coordinate],
    ) -> tuple[SnapMatch, ...]:
        # Ajuste geodésico directo con Coordinate.distance_to (sin librerías espaciales extra)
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