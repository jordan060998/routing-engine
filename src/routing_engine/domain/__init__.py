# Reexporta los objetos públicos del dominio
from routing_engine.domain.exceptions import (
    InvalidCoordinateError,
    InvalidMatrixInputError,
    InvalidSpeedProfileError,
    NoRouteFoundError,
    RoutingEngineError,
)
from routing_engine.domain.models import (
    Coordinate,
    OptimizationCriterion,
    PointId,
    RoadType,
    Route,
    RoutingMatrix,
    Segment,
    SnapReport,
)
from routing_engine.domain.profiles import (
    MAX_LEGAL_PROFILE,
    OPERATIONAL_PROFILE,
    SpeedProfile,
)

__all__ = [
    "Coordinate",
    "InvalidCoordinateError",
    "InvalidMatrixInputError",
    "InvalidSpeedProfileError",
    "MAX_LEGAL_PROFILE",
    "NoRouteFoundError",
    "OPERATIONAL_PROFILE",
    "OptimizationCriterion",
    "PointId",
    "RoadType",
    "Route",
    "RoutingEngineError",
    "RoutingMatrix",
    "Segment",
    "SnapReport",
    "SpeedProfile",
]