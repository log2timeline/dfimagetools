#!/usr/bin/env python3
"""Tests for function decorators."""

import unittest
import warnings

from dfimagetools import decorators

from tests import test_lib


@decorators.deprecated
def _DeprecatedTestFunction(value):
    """Test function marked as deprecated.

    Args:
      value (int): input value.

    Returns:
      int: input value plus one.
    """
    return value + 1


class DecoratorsTest(test_lib.BaseTestCase):
    """Tests for function decorators."""

    def testDeprecated(self):
        """Tests the deprecated decorator."""
        with warnings.catch_warnings(record=True) as caught_warnings:
            result = _DeprecatedTestFunction(41)

        self.assertEqual(result, 42)
        self.assertEqual(len(caught_warnings), 1)
        self.assertIs(caught_warnings[0].category, DeprecationWarning)
        self.assertIn("_DeprecatedTestFunction", str(caught_warnings[0].message))
        self.assertEqual(_DeprecatedTestFunction.__name__, "_DeprecatedTestFunction")


if __name__ == "__main__":
    unittest.main()
