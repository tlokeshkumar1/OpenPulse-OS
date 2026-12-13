"""Immutable and JSON-compatible data models."""

from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from enum import Enum


def json_value(value):

    if isinstance(value, Enum):
        return json_value(value.value)

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, bytes):
        return value.hex(" ")

    if is_dataclass(value):
        return {
            field.name: json_value(
                getattr(value, field.name)
            )
            for field in fields(value)
        }

    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]

    if isinstance(value, dict):
        return {
            str(key): json_value(item)
            for key, item in value.items()
        }

    return value


class Model:

    def to_dict(self):
        return json_value(self)


class SemanticStatus(str, Enum):

    RAW = "raw"
    CANDIDATE = "candidate"
    SOURCE_VERIFIED = "source_verified"
    DISPLAY_VERIFIED = "display_verified"


@dataclass(frozen=True)
class SampleSeries(Model):

    values: tuple[int, ...]
    frequency_raw: int
    raw: bytes
    unit: str | None = None

    sample_interval_minutes_candidate: int | None = None

    semantic_status: SemanticStatus = SemanticStatus.RAW

    def __post_init__(self):

        if not isinstance(self.values, tuple):
            raise TypeError("Samples must be a tuple")

        if any(
            type(value) is not int or value < 0
            for value in self.values
        ):
            raise ValueError("Invalid raw sample")

        if (
            type(self.frequency_raw) is not int
            or self.frequency_raw <= 0
        ):
            raise ValueError("Invalid frequency")

        if not isinstance(self.raw, bytes):
            raise TypeError("Raw payload must be bytes")

        interval = self.sample_interval_minutes_candidate

        if interval is not None and (
            type(interval) is not int or interval <= 0
        ):
            raise ValueError("Invalid interval")

        if not isinstance(
            self.semantic_status, SemanticStatus
        ):
            raise TypeError("Invalid semantic status")

    @property
    def sample_count(self):
        return len(self.values)

    @property
    def nonzero_sample_count(self):
        return sum(value != 0 for value in self.values)

    @property
    def zero_sample_count(self):
        return self.sample_count - self.nonzero_sample_count

    @property
    def raw_total(self):
        return sum(self.values)

    @property
    def nonzero_values(self):
        return tuple(
            value for value in self.values
            if value != 0
        )

    @property
    def nonzero_minimum(self):
        return min(self.nonzero_values, default=None)

    @property
    def nonzero_maximum(self):
        return max(self.nonzero_values, default=None)

    @property
    def nonzero_average(self):

        values = self.nonzero_values

        if not values:
            return None

        return sum(values) / len(values)


@dataclass(frozen=True)
class TimedSample(Model):

    timestamp: datetime
    value_raw: int
    raw: bytes
    unit: str | None = None

    semantic_status: SemanticStatus = SemanticStatus.RAW

    def __post_init__(self):

        if not isinstance(self.timestamp, datetime):
            raise TypeError("Invalid timestamp")

        if (
            self.timestamp.tzinfo is None
            or self.timestamp.utcoffset() is None
        ):
            raise ValueError("Timezone-aware timestamp required")

        if (
            type(self.value_raw) is not int
            or self.value_raw < 0
        ):
            raise ValueError("Invalid measurement")

        if not isinstance(self.raw, bytes):
            raise TypeError("Raw payload must be bytes")

        if not isinstance(
            self.semantic_status, SemanticStatus
        ):
            raise TypeError("Invalid semantic status")
