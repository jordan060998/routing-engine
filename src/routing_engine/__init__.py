# API pública estable del paquete routing_engine
from routing_engine.adapters.algorithms import AStarStrategy, DijkstraStrategy
from routing_engine.adapters.providers import (
    OSMNetworkProvider,
    SyntheticEdge,
    SyntheticNetworkProvider,
    SyntheticNode,
)
from routing_engine.application import (
    NetworkProvider,
    RoadNetwork,
    RouteStrategy,
    RoutingEngine,
    RoutingService,
    SnapMatch,
)
from routing_engine.domain import (
    MAX_LEGAL_PROFILE,
    OPERATIONAL_PROFILE,
    Coordinate,
    InvalidCoordinateError,
    InvalidMatrixInputError,
    InvalidSpeedProfileError,
    NoRouteFoundError,
    OptimizationCriterion,
    PointId,
    RoadType,
    Route,
    RoutingEngineError,
    RoutingMatrix,
    Segment,
    SnapReport,
    SpeedProfile,
)

__version__ = "0.1.0"

__all__ = [
    "AStarStrategy",
    "Coordinate",
    "DijkstraStrategy",
    "InvalidCoordinateError",
    "InvalidMatrixInputError",
    "InvalidSpeedProfileError",
    "MAX_LEGAL_PROFILE",
    "NetworkProvider",
    "NoRouteFoundError",
    "OPERATIONAL_PROFILE",
    "OSMNetworkProvider",
    "OptimizationCriterion",
    "PointId",
    "RoadNetwork",
    "RoadType",
    "Route",
    "RouteStrategy",
    "RoutingEngine",
    "RoutingEngineError",
    "RoutingMatrix",
    "RoutingService",
    "Segment",
    "SnapMatch",
    "SnapReport",
    "SpeedProfile",
    "SyntheticEdge",
    "SyntheticNetworkProvider",
    "SyntheticNode",
    "__version__",
]