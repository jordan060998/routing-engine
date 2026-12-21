from collections.abc import Mapping

from routing_engine.application.ports import (
    NetworkProvider,
    RoadNetwork,
    RouteStrategy,
    RoutingService,
)
from routing_engine.application.use_cases import CalculateRoute, GenerateMatrices
from routing_engine.domain.models import (
    Coordinate,
    OptimizationCriterion,
    PointId,
    Route,
    RoutingMatrix,
)
from routing_engine.domain.profiles import OPERATIONAL_PROFILE, SpeedProfile


class RoutingEngine(RoutingService):
    # Fachada principal: recibe un proveedor de red y un algoritmo intercambiables

    def __init__(
        self,
        provider: NetworkProvider,
        strategy: RouteStrategy,
        profile: SpeedProfile = OPERATIONAL_PROFILE,
    ) -> None:
        self._provider = provider
        self._strategy = strategy
        self._profile = profile
        # Carga la red una sola vez al inicializar para fallar rápido si la fuente falla
        self._network = self._provider.load_network()
        self._calculate_route = CalculateRoute(self._network, self._provider)
        self._generate_matrices = GenerateMatrices(self._network, self._provider)

    @property
    def network(self) -> RoadNetwork:
        return self._network

    @property
    def profile(self) -> SpeedProfile:
        return self._profile

    @profile.setter
    def profile(self, value: SpeedProfile) -> None:
        # Permite cambiar entre perfiles (ej. operativo vs. max_legal) sin recargar el mapa
        self._profile = value

    @property
    def strategy(self) -> RouteStrategy:
        return self._strategy

    @strategy.setter
    def strategy(self, value: RouteStrategy) -> None:
        # Permite intercambiar Dijkstra por A* u otro algoritmo en caliente
        self._strategy = value

    def shortest_route(self, origin: Coordinate, destination: Coordinate) -> Route:
        return self._calculate_route.execute(
            origin=origin,
            destination=destination,
            criterion=OptimizationCriterion.DISTANCE,
            strategy=self._strategy,
            profile=self._profile,
        )

    def fastest_route(self, origin: Coordinate, destination: Coordinate) -> Route:
        return self._calculate_route.execute(
            origin=origin,
            destination=destination,
            criterion=OptimizationCriterion.TIME,
            strategy=self._strategy,
            profile=self._profile,
        )

    def distance_matrices(self, points: Mapping[PointId, Coordinate]) -> RoutingMatrix:
        return self._generate_matrices.execute(
            points=points,
            criterion=OptimizationCriterion.DISTANCE,
            strategy=self._strategy,
            profile=self._profile,
        )

    def time_matrices(self, points: Mapping[PointId, Coordinate]) -> RoutingMatrix:
        return self._generate_matrices.execute(
            points=points,
            criterion=OptimizationCriterion.TIME,
            strategy=self._strategy,
            profile=self._profile,
        )