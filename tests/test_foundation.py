import unittest

import openpulse

from openpulse.constants import (
    Command,
    FitnessType,
    ALLOWED_COMMANDS,
    BLOCKED_COMMANDS,
    FITNESS_RESPONSE_FIELDS,
    READY,
    COMPLETE,
    RX_UUID,
    TX_UUID
)

from openpulse.exceptions import (
    OpenPulseError,
    ProtocolError,
    DecodeError,
    IdentifierMismatchError
)


class FoundationTests(unittest.TestCase):

    def test_version(self):
        self.assertEqual(
            openpulse.__version__, "0.1.0"
        )

    def test_device_command(self):
        self.assertEqual(Command.DEVICE_INFO, 32)

    def test_battery_command(self):
        self.assertEqual(Command.BATTERY_INFO, 33)

    def test_identifier_command(self):
        self.assertEqual(
            Command.FITNESS_IDENTIFIERS, 112
        )

    def test_fitness_command(self):
        self.assertEqual(Command.FITNESS_RECORD, 113)

    def test_allowed_commands(self):
        self.assertEqual(
            ALLOWED_COMMANDS,
            {32, 33, 112, 113}
        )

    def test_confirmation_blocked(self):
        self.assertIn(115, BLOCKED_COMMANDS)
        self.assertNotIn(115, ALLOWED_COMMANDS)

    def test_command_sets_disjoint(self):
        self.assertFalse(
            ALLOWED_COMMANDS & BLOCKED_COMMANDS
        )

    def test_fitness_types(self):
        self.assertEqual(
            {item.value for item in FitnessType},
            {0, 2, 5, 7, 11, 12}
        )

    def test_response_fields(self):
        self.assertEqual(
            FITNESS_RESPONSE_FIELDS,
            {
                0: 4,
                2: 6,
                5: 9,
                7: 11,
                11: 14,
                12: 15
            }
        )

    def test_stress_mapping(self):
        self.assertEqual(
            FitnessType.OFFLINE_STRESS, 7
        )

    def test_ready_packet(self):
        self.assertEqual(
            READY.hex(),
            "000001010000"
        )

    def test_complete_packet(self):
        self.assertEqual(
            COMPLETE.hex(),
            "000001000000"
        )

    def test_characteristics(self):
        self.assertNotEqual(RX_UUID, TX_UUID)
        self.assertTrue(
            RX_UUID.startswith("16186f01")
        )
        self.assertTrue(
            TX_UUID.startswith("16186f02")
        )

    def test_exception_hierarchy(self):
        self.assertTrue(
            issubclass(
                IdentifierMismatchError,
                DecodeError
            )
        )
        self.assertTrue(
            issubclass(DecodeError, ProtocolError)
        )
        self.assertTrue(
            issubclass(ProtocolError, OpenPulseError)
        )


if __name__ == "__main__":
    unittest.main()
