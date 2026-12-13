"""OpenPulse exception hierarchy."""


class OpenPulseError(Exception):
    pass


class DeviceNotFoundError(OpenPulseError):
    pass


class ConnectionError(OpenPulseError):
    pass


class TransportError(OpenPulseError):
    pass


class ProtocolError(OpenPulseError):
    pass


class ResponseTimeoutError(TransportError):
    pass


class FragmentError(TransportError):
    pass


class DecodeError(ProtocolError):
    pass


class UnsupportedCommandError(ProtocolError):
    pass


class IdentifierMismatchError(DecodeError):
    pass


class UnsupportedFitnessTypeError(ProtocolError):
    pass
