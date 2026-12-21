from collections.abc import Mapping
from dataclasses import dataclass
import math
from types import MappingProxyType

from routing_engine.domain.exceptions import InvalidSpeedProfileError
from routing_engine.domain.models import RoadType


@dataclass(frozen=True)
class SpeedProfile:
    # Perfil inmutable de velocidades por tipo de vía (km/h)
    name: str
    speeds_kph: Mapping[RoadType, float]
    fallback_kph: float = 15.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.fallback_kph) or self.fallback_kph <= 0.0:
            raise InvalidSpeedProfileError(
                f"fallback_kph must be finite and positive, got {self.fallback_kph!r}."
            )

        validated: dict[RoadType, float] = {}
        for road_type, speed in self.speeds_kph.items():
            speed_f = float(speed)
            if not math.isfinite(speed_f) or speed_f <= 0.0:
                raise InvalidSpeedProfileError(
                    f"Invalid speed for {road_type.value}: {speed!r}. Must be > 0."
                )
            validated[road_type] = speed_f

        # MappingProxyType garantiza que nadie pueda mutar el diccionario después de creado
        object.__setattr__(self, "speeds_kph", MappingProxyType(validated))

    def speed_for(self, road_type: RoadType) -> float:
        # Retorna la velocidad aplicable al tipo de vía o el valor de respaldo
        return self.speeds_kph.get(road_type, self.fallback_kph)

    @property
    def max_speed_kph(self) -> float:
        # Velocidad máxima del perfil (clave para heurística admisible en A*)
        return max((*self.speeds_kph.values(), self.fallback_kph))


# Perfil operativo realista para patrullaje urbano (15-30 km/h)
OPERATIONAL_PROFILE = SpeedProfile(
    name="operational",
    speeds_kph={
        RoadType.PRIMARY: 30.0,
        RoadType.PRIMARY_LINK: 25.0,
        RoadType.SECONDARY: 25.0,
        RoadType.SECONDARY_LINK: 20.0,
        RoadType.TERTIARY: 20.0,
        RoadType.TERTIARY_LINK: 20.0,
        RoadType.RESIDENTIAL: 15.0,
        RoadType.UNCLASSIFIED: 15.0,
        RoadType.OTHER: 15.0,
    },
    fallback_kph=15.0,
)

# Perfil de topes legales urbanos referenciados en el estudio (30-50 km/h)
MAX_LEGAL_PROFILE = SpeedProfile(
    name="max_legal",
    speeds_kph={
        RoadType.PRIMARY: 50.0,
        RoadType.PRIMARY_LINK: 30.0,
        RoadType.SECONDARY: 50.0,
        RoadType.SECONDARY_LINK: 30.0,
        RoadType.TERTIARY: 30.0,
        RoadType.TERTIARY_LINK: 30.0,
        RoadType.RESIDENTIAL: 30.0,
        RoadType.UNCLASSIFIED: 30.0,
        RoadType.OTHER: 30.0,
    },
    fallback_kph=30.0,
)