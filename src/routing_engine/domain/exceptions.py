# Errores propios del dominio (independientes del proveedor de mapas o algoritmo)


class RoutingEngineError(Exception):
    """Base exception for all routing engine domain errors."""


class InvalidCoordinateError(RoutingEngineError):
    """Raised when latitude or longitude values are out of bounds or not finite."""


class InvalidSpeedProfileError(RoutingEngineError):
    """Raised when a speed profile contains non-positive or invalid values."""


class InvalidMatrixInputError(RoutingEngineError):
    """Raised when matrix inputs are inconsistent, duplicated, or malformed."""


class NoRouteFoundError(RoutingEngineError):
    """Raised when no valid directed path connects origin and destination."""