from dataclasses import dataclass
from enum import Enum
import math
from typing import TypeAlias

from routing_engine.domain.exceptions import (
    InvalidCoordinateError,
    InvalidMatrixInputError,
    RoutingEngineError,
)

# Tipo permitido para las etiquetas externas de puntos (ej. 0, 1, "base", "PC-1")
PointId: TypeAlias = str | int

# Radio medio terrestre (m) para distancia geodésica aproximada (Haversine)
_EARTH_RADIUS_M = 6_371_008.8


class RoadType(str, Enum):
    # Clasificación vial neutra; cada adaptador traduce sus etiquetas a este enum
    PRIMARY = "primary"
    PRIMARY_LINK = "primary_link"
    SECONDARY = "secondary"
    SECONDARY_LINK = "secondary_link"
    TERTIARY = "tertiary"
    TERTIARY_LINK = "tertiary_link"
    RESIDENTIAL = "residential"
    UNCLASSIFIED = "unclassified"
    OTHER = "other"


class OptimizationCriterion(str, Enum):
    # Criterio principal para calcular rutas y matrices
    DISTANCE = "distance"
    TIME = "time"


@dataclass(frozen=True)
class Coordinate:
    # Value Object inmutable: evita confundir el orden (lat, lon) vs (lon, lat)
    lat: float
    lon: float

    def __post_init__(self) -> None:
        lat = float(self.lat)
        lon = float(self.lon)

        if not (math.isfinite(lat) and -90.0 <= lat <= 90.0):
            raise InvalidCoordinateError(
                f"Invalid latitude: {self.lat!r}. Expected [-90, 90]."
            )
        if not (math.isfinite(lon) and -180.0 <= lon <= 180.0):
            raise InvalidCoordinateError(
                f"Invalid longitude: {self.lon!r}. Expected [-180, 180]."
            )

        object.__setattr__(self, "lat", lat)
        object.__setattr__(self, "lon", lon)

    def distance_to(self, other: "Coordinate") -> float:
        # Distancia geodésica aproximada en metros (Haversine) sobre esfera terrestre
        lat1 = math.radians(self.lat)
        lon1 = math.radians(self.lon)
        lat2 = math.radians(other.lat)
        lon2 = math.radians(other.lon)

        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = (
            math.sin(dlat / 2.0) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2.0) ** 2
        )
        # Limita [0, 1] para evitar errores por redondeo flotante dentro de sqrt/asin
        a = min(1.0, max(0.0, a))
        return 2.0 * _EARTH_RADIUS_M * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class Segment:
    # Representa un tramo dirigido individual de una ruta o red
    distance_m: float
    travel_time_min: float
    road_type: RoadType = RoadType.OTHER
    name: str | None = None

    def __post_init__(self) -> None:
        if self.distance_m < 0.0 or not math.isfinite(self.distance_m):
            raise RoutingEngineError(f"Invalid segment distance_m: {self.distance_m!r}")
        if self.travel_time_min < 0.0 or not math.isfinite(self.travel_time_min):
            raise RoutingEngineError(
                f"Invalid segment travel_time_min: {self.travel_time_min!r}"
            )


@dataclass(frozen=True)
class SnapReport:
    # Auditoría del ajuste de una coordenada al nodo vial conectado más cercano
    point_id: PointId
    input_coordinate: Coordinate
    snapped_coordinate: Coordinate
    snap_distance_m: float
    internal_node_id: str  # ID opaco del proveedor (no expone términos como "osmid")

    def __post_init__(self) -> None:
        if self.snap_distance_m < 0.0 or not math.isfinite(self.snap_distance_m):
            raise RoutingEngineError(
                f"Invalid snap_distance_m: {self.snap_distance_m!r}"
            )


@dataclass(frozen=True)
class Route:
    # Resultado completo de una ruta punto a punto (métrica principal y secundaria del mismo camino)
    origin: Coordinate
    destination: Coordinate
    criterion: OptimizationCriterion
    distance_m: float
    travel_time_min: float
    coordinates: tuple[Coordinate, ...]
    origin_snap_m: float = 0.0
    destination_snap_m: float = 0.0

    def __post_init__(self) -> None:
        for label, value in (
            ("distance_m", self.distance_m),
            ("travel_time_min", self.travel_time_min),
            ("origin_snap_m", self.origin_snap_m),
            ("destination_snap_m", self.destination_snap_m),
        ):
            if value < 0.0 or not math.isfinite(value):
                raise RoutingEngineError(f"Invalid route {label}: {value!r}")

    @property
    def node_count(self) -> int:
        # Número de intersecciones/vértices recorridos en la ruta
        return len(self.coordinates)


@dataclass(frozen=True)
class RoutingMatrix:
    # Ambas matrices (distancia y tiempo) se miden sobre el MISMO camino elegido según criterion
    criterion: OptimizationCriterion
    point_ids: tuple[PointId, ...]
    distance_m: tuple[tuple[float, ...], ...]
    travel_time_min: tuple[tuple[float, ...], ...]
    snap_reports: tuple[SnapReport, ...] = ()
    reachable: tuple[tuple[bool, ...], ...] = ()

    def __post_init__(self) -> None:
        size = len(self.point_ids)
        if len(set(self.point_ids)) != size:
            raise InvalidMatrixInputError("point_ids must be unique.")

        for name, matrix in (
            ("distance_m", self.distance_m),
            ("travel_time_min", self.travel_time_min),
        ):
            if len(matrix) != size or any(len(row) != size for row in matrix):
                raise InvalidMatrixInputError(
                    f"Matrix '{name}' must have shape {size}x{size}."
                )
            for row in matrix:
                if any(not math.isfinite(value) and value != math.inf for value in row):
                    raise InvalidMatrixInputError(
                        f"Matrix '{name}' contains an invalid non-finite value."
                    )

        if not self.reachable:
            reachable = tuple(
                tuple(
                    i == j
                    or (
                        math.isfinite(self.distance_m[i][j])
                        and math.isfinite(self.travel_time_min[i][j])
                    )
                    for j in range(size)
                )
                for i in range(size)
            )
            object.__setattr__(self, "reachable", reachable)
        elif (
            len(self.reachable) != size
            or any(len(row) != size for row in self.reachable)
        ):
            raise InvalidMatrixInputError(
                f"Matrix 'reachable' must have shape {size}x{size}."
            )

    def get_distance(self, origin_id: PointId, destination_id: PointId) -> float:
        i = self.point_ids.index(origin_id)
        j = self.point_ids.index(destination_id)
        return self.distance_m[i][j]

    def get_time(self, origin_id: PointId, destination_id: PointId) -> float:
        i = self.point_ids.index(origin_id)
        j = self.point_ids.index(destination_id)
        return self.travel_time_min[i][j]

    def is_reachable(self, origin_id: PointId, destination_id: PointId) -> bool:
        i = self.point_ids.index(origin_id)
        j = self.point_ids.index(destination_id)
        return self.reachable[i][j]