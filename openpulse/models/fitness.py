"""Typed fitness record models."""

from dataclasses import dataclass
from typing import ClassVar

from openpulse.constants import FitnessType

from openpulse.protocol.identifiers import (
    FitnessIdentifier
)

from openpulse.models.base import (
    Model,
    SampleSeries,
    TimedSample
)


@dataclass(frozen=True)
class FitnessRecord(Model):

    identifier: FitnessIdentifier
    raw_payload: bytes

    EXPECTED_TYPE: ClassVar[int | None] = None

    def __post_init__(self):

        if not isinstance(
            self.identifier, FitnessIdentifier
        ):
            raise TypeError("Invalid identifier")

        if not isinstance(self.raw_payload, bytes):
            raise TypeError("Invalid raw payload")

        if (
            self.EXPECTED_TYPE is not None
            and self.identifier.fitness_type
            != self.EXPECTED_TYPE
        ):
            raise ValueError("Fitness category mismatch")

    @property
    def timestamp(self):
        return self.identifier.timestamp


@dataclass(frozen=True)
class DailyActivity(FitnessRecord):

    EXPECTED_TYPE: ClassVar[int] = (
        FitnessType.DAILY_ACTIVITY
    )

    steps: SampleSeries
    distance: SampleSeries
    calories: SampleSeries

    def __post_init__(self):

        super().__post_init__()

        for series in (
            self.steps,
            self.distance,
            self.calories
        ):
            if not isinstance(series, SampleSeries):
                raise TypeError("Invalid activity series")

    @property
    def total_steps(self):
        return self.steps.raw_total

    @property
    def distance_raw(self):
        return self.distance.raw_total

    @property
    def calories_raw(self):
        return self.calories.raw_total


@dataclass(frozen=True)
class HeartRateData(FitnessRecord):

    EXPECTED_TYPE: ClassVar[int] = (
        FitnessType.CONTINUOUS_HEART_RATE
    )

    series: SampleSeries

    def __post_init__(self):

        super().__post_init__()

        if not isinstance(self.series, SampleSeries):
            raise TypeError("Invalid heart rate series")

    @property
    def has_nonzero_samples(self):
        return self.series.nonzero_sample_count > 0


@dataclass(frozen=True)
class TimedFitnessRecord(FitnessRecord):

    samples: tuple[TimedSample, ...]

    def __post_init__(self):

        super().__post_init__()

        if not isinstance(self.samples, tuple):
            raise TypeError("Samples must be a tuple")

        if any(
            not isinstance(sample, TimedSample)
            for sample in self.samples
        ):
            raise TypeError("Invalid timed sample")

    @property
    def sample_count(self):
        return len(self.samples)


@dataclass(frozen=True)
class BloodOxygenData(TimedFitnessRecord):

    EXPECTED_TYPE: ClassVar[int] = (
        FitnessType.OFFLINE_BLOOD_OXYGEN
    )


@dataclass(frozen=True)
class StressData(TimedFitnessRecord):

    EXPECTED_TYPE: ClassVar[int] = (
        FitnessType.OFFLINE_STRESS
    )


@dataclass(frozen=True)
class StandingData(FitnessRecord):

    EXPECTED_TYPE: ClassVar[int] = (
        FitnessType.EFFECTIVE_STANDING
    )

    series: SampleSeries

    def __post_init__(self):

        super().__post_init__()

        if not isinstance(self.series, SampleSeries):
            raise TypeError("Invalid standing series")


@dataclass(frozen=True)
class ActivityDurationData(FitnessRecord):

    EXPECTED_TYPE: ClassVar[int] = (
        FitnessType.ACTIVITY_DURATION
    )

    series: SampleSeries

    def __post_init__(self):

        super().__post_init__()

        if not isinstance(self.series, SampleSeries):
            raise TypeError("Invalid duration series")
