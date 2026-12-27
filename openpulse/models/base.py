"""Immutable and JSON-compatible data models."""

from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from enum import Enum


_JSON_SCALAR_TYPES = frozenset(
    (int, str, float, bool, type(None))
)


def json_value(value):

    value_type = type(value)

    if value_type in _JSON_SCALAR_TYPES:
        return value

    if value_type is SampleSeries:
        return value.to_dict()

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

        raw_total = 0
        nonzero_sample_count = 0
        nonzero_minimum = None
        nonzero_maximum = None

        for value in self.values:
            if type(value) is not int or value < 0:
                raise ValueError("Invalid raw sample")

            if value != 0:
                raw_total += value
                nonzero_sample_count += 1

                if (
                    nonzero_minimum is None
                    or value < nonzero_minimum
                ):
                    nonzero_minimum = value

                if (
                    nonzero_maximum is None
                    or value > nonzero_maximum
                ):
                    nonzero_maximum = value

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

        object.__setattr__(self, "_raw_total", raw_total)
        object.__setattr__(
            self,
            "_nonzero_sample_count",
            nonzero_sample_count
        )
        object.__setattr__(
            self,
            "_nonzero_minimum",
            nonzero_minimum
        )
        object.__setattr__(
            self,
            "_nonzero_maximum",
            nonzero_maximum
        )
        object.__setattr__(self, "_nonzero_values", None)

    def to_dict(self):

        if type(self) is SampleSeries:
            unit = (
                self.unit
                if type(self.unit) in _JSON_SCALAR_TYPES
                else json_value(self.unit)
            )
            return {
                "values": list(self.values),
                "frequency_raw": self.frequency_raw,
                "raw": self.raw.hex(" "),
                "unit": unit,
                "sample_interval_minutes_candidate": (
                    self.sample_interval_minutes_candidate
                ),
                "semantic_status": (
                    self.semantic_status.value
                )
            }

        return super().to_dict()

    @property
    def sample_count(self):
        return len(self.values)

    @property
    def nonzero_sample_count(self):
        return self._nonzero_sample_count

    @property
    def zero_sample_count(self):
        return len(self.values) - self._nonzero_sample_count

    @property
    def raw_total(self):
        return self._raw_total

    @property
    def nonzero_values(self):

        cached = self._nonzero_values

        if cached is None:
            if self._nonzero_sample_count == 0:
                cached = ()
            elif self._nonzero_sample_count == len(self.values):
                cached = self.values
            else:
                cached = tuple(
                    value for value in self.values
                    if value != 0
                )
            object.__setattr__(
                self, "_nonzero_values", cached
            )

        return cached

    @property
    def nonzero_minimum(self):
        return self._nonzero_minimum

    @property
    def nonzero_maximum(self):
        return self._nonzero_maximum

    @property
    def nonzero_average(self):

        if self._nonzero_sample_count == 0:
            return None

        return self._raw_total / self._nonzero_sample_count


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
