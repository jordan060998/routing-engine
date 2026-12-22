from dataclasses import FrozenInstanceError
import math

import pytest

from routing_engine.domain import (
    MAX_LEGAL_PROFILE,
    OPERATIONAL_PROFILE,
    Coordinate,
    InvalidCoordinateError,
    InvalidMatrixInputError,
    InvalidSpeedProfileError,
    OptimizationCriterion,
    RoadType,
    Route,
    RoutingEngineError,
    RoutingMatrix,
    Segment,
    SnapReport,
    SpeedProfile,
)


class TestCoordinate:
    def test_valid_coordinate_casts_to_float_and_is_immutable(self) -> None:
        coord = Coordinate(lat=-8, lon=-79)
        assert isinstance(coord.lat, float)
        assert isinstance(coord.lon, float)

        with pytest.raises(FrozenInstanceError):
            coord.lat = -8.1  # type: ignore[misc]

    @pytest.mark.parametrize(
        ("lat", "lon"),
        [
            (-90.1, -79.0),
            (90.1, -79.0),
            (-8.0, -180.1),
            (-8.0, 180.1),
            (math.nan, -79.0),
            (-8.0, math.inf),
        ],
    )
    def test_rejects_out_of_bounds_or_non_finite_values(
        self, lat: float, lon: float
    ) -> None:
        with pytest.raises(InvalidCoordinateError):
            Coordinate(lat=lat, lon=lon)

    def test_distance_to_haversine_properties(self) -> None:
        origin = Coordinate(lat=0.0, lon=0.0)
        east_one_degree = Coordinate(lat=0.0, lon=1.0)

        assert origin.distance_to(origin) == 0.0
        # 1 grado de longitud en el ecuador equivale a ~111,195 m
        assert origin.distance_to(east_one_degree) == pytest.approx(
            111_195.08, rel=1e-4
        )
        assert origin.distance_to(east_one_degree) == pytest.approx(
            east_one_degree.distance_to(origin)
        )


class TestSpeedProfile:
    def test_rejects_non_positive_or_non_finite_speeds(self) -> None:
        with pytest.raises(InvalidSpeedProfileError):
            SpeedProfile(name="bad", speeds_kph={RoadType.RESIDENTIAL: 0.0})
        with pytest.raises(InvalidSpeedProfileError):
            SpeedProfile(name="bad", speeds_kph={RoadType.PRIMARY: -30.0})
        with pytest.raises(InvalidSpeedProfileError):
            SpeedProfile(name="bad", speeds_kph={}, fallback_kph=math.nan)

    def test_speeds_mapping_is_immutable_and_uses_fallback(self) -> None:
        profile = SpeedProfile(
            name="custom",
            speeds_kph={RoadType.PRIMARY: 40.0},
            fallback_kph=12.0,
        )
        assert profile.speed_for(RoadType.PRIMARY) == 40.0
        assert profile.speed_for(RoadType.RESIDENTIAL) == 12.0
        assert profile.max_speed_kph == 40.0

        with pytest.raises(TypeError):
            profile.speeds_kph[RoadType.PRIMARY] = 99.0  # type: ignore[index]

    def test_default_profiles_expose_expected_speeds(self) -> None:
        assert OPERATIONAL_PROFILE.speed_for(RoadType.PRIMARY) == 30.0
        assert OPERATIONAL_PROFILE.speed_for(RoadType.RESIDENTIAL) == 15.0
        assert MAX_LEGAL_PROFILE.speed_for(RoadType.PRIMARY) == 50.0
        assert MAX_LEGAL_PROFILE.speed_for(RoadType.RESIDENTIAL) == 30.0


class TestDomainModels:
    def test_segment_and_snap_report_reject_negative_values(self) -> None:
        coord = Coordinate(lat=-8.08, lon=-79.00)

        with pytest.raises(RoutingEngineError):
            Segment(distance_m=-1.0, travel_time_min=0.5)
        with pytest.raises(RoutingEngineError):
            Segment(distance_m=10.0, travel_time_min=math.nan)
        with pytest.raises(RoutingEngineError):
            SnapReport(
                point_id=0,
                input_coordinate=coord,
                snapped_coordinate=coord,
                snap_distance_m=-0.1,
                internal_node_id="A",
            )

    def test_route_exposes_node_count_and_validates_metrics(self) -> None:
        a = Coordinate(lat=-8.080, lon=-79.000)
        b = Coordinate(lat=-8.081, lon=-79.001)
        route = Route(
            origin=a,
            destination=b,
            criterion=OptimizationCriterion.DISTANCE,
            distance_m=150.0,
            travel_time_min=0.6,
            coordinates=(a, b),
        )
        assert route.node_count == 2

        with pytest.raises(RoutingEngineError):
            Route(
                origin=a,
                destination=b,
                criterion=OptimizationCriterion.TIME,
                distance_m=150.0,
                travel_time_min=-0.2,
                coordinates=(a, b),
            )

    def test_routing_matrix_validation_and_lookup(self) -> None:
        matrix = RoutingMatrix(
            criterion=OptimizationCriterion.TIME,
            point_ids=("base", 1),
            distance_m=((0.0, 450.0), (500.0, 0.0)),
            travel_time_min=((0.0, 0.9), (1.2, 0.0)),
        )
        assert matrix.get_distance("base", 1) == 450.0
        assert matrix.get_time(1, "base") == 1.2
        assert matrix.is_reachable("base", 1)

        with pytest.raises(InvalidMatrixInputError):
            RoutingMatrix(
                criterion=OptimizationCriterion.TIME,
                point_ids=(0, 0),
                distance_m=((0.0, 1.0), (1.0, 0.0)),
                travel_time_min=((0.0, 1.0), (1.0, 0.0)),
            )

        with pytest.raises(InvalidMatrixInputError):
            RoutingMatrix(
                criterion=OptimizationCriterion.DISTANCE,
                point_ids=(0, 1),
                distance_m=((0.0, 1.0),),
                travel_time_min=((0.0, 1.0), (1.0, 0.0)),
            )