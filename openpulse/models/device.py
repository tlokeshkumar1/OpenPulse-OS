"""Device identity and battery models."""

from dataclasses import dataclass

from openpulse.models.base import Model


@dataclass(frozen=True)
class BatteryInfo(Model):

    percentage: int
    charge_state_raw: int
    charge_state: str | None = None

    charge_state_verified: bool = False

    def __post_init__(self):

        if (
            type(self.percentage) is not int
            or not 0 <= self.percentage <= 100
        ):
            raise ValueError("Invalid battery percentage")

        if (
            type(self.charge_state_raw) is not int
            or self.charge_state_raw < 0
        ):
            raise ValueError("Invalid charge state")


@dataclass(frozen=True)
class DeviceInfo(Model):

    firmware_version: str
    equipment_id: str
    mac_address: str
    serial_number: str
    battery: BatteryInfo

    protocol: str = "Apricot"

    def __post_init__(self):

        if not isinstance(self.battery, BatteryInfo):
            raise TypeError("Invalid battery model")

        for value in (
            self.firmware_version,
            self.equipment_id,
            self.mac_address,
            self.serial_number
        ):
            if not isinstance(value, str) or not value:
                raise ValueError("Invalid device identity")
