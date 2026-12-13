import unittest

from openpulse.transport.apricot import ApricotTransport


class HardeningTests(unittest.TestCase):

    def test_timeout_zero(self):
        with self.assertRaises(ValueError):
            ApricotTransport(response_timeout=0)

    def test_timeout_negative(self):
        with self.assertRaises(ValueError):
            ApricotTransport(response_timeout=-1)

    def test_timeout_nan(self):
        with self.assertRaises(ValueError):
            ApricotTransport(response_timeout=float("nan"))

    def test_timeout_infinity(self):
        with self.assertRaises(ValueError):
            ApricotTransport(response_timeout=float("inf"))

    def test_timeout_negative_infinity(self):
        with self.assertRaises(ValueError):
            ApricotTransport(response_timeout=float("-inf"))

    def test_timeout_boolean(self):
        with self.assertRaises(ValueError):
            ApricotTransport(response_timeout=True)

    def test_timeout_string(self):
        with self.assertRaises(ValueError):
            ApricotTransport(response_timeout="30")

    def test_timeout_valid_integer(self):
        transport = ApricotTransport(response_timeout=30)
        self.assertEqual(transport.response_timeout, 30)

    def test_timeout_valid_float(self):
        transport = ApricotTransport(response_timeout=0.5)
        self.assertEqual(transport.response_timeout, 0.5)


if __name__ == "__main__":
    unittest.main()
