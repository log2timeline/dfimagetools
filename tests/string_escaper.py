#!/usr/bin/env python3
"""Tests for the helper to escape strings."""

import unittest

from dfimagetools import definitions
from dfimagetools import string_escaper

from tests import test_lib


class StringEscaperTest(test_lib.BaseTestCase):
    """Tests for the string escaper."""

    def testEscapeString(self):
        """Tests the EscapeString function."""
        escape_characters = {"/": "\\/", "\\": "\\\\", "]": "\\]", "^": "\\^"}
        escape_characters.update(definitions.NON_PRINTABLE_CHARACTERS)

        test_escaper = string_escaper.StringEscaper(escape_characters)

        # Printable characters.
        for string in ("", "file.txt", "Program Files", "\u00fcber", "a|b"):
            self.assertEqual(test_escaper.EscapeString(string), string)

        # Non-printable character that is not escaped.
        self.assertEqual(test_escaper.EscapeString("a\u00adb"), "a\u00adb")

        # Mixed printable and non-printable characters.
        self.assertEqual(test_escaper.EscapeString("a/\tb"), "a\\/\\x09b")

        # Every escape character.
        for character, escaped_character in escape_characters.items():
            if isinstance(character, int):
                character = chr(character)

            escaped_string = test_escaper.EscapeString(f"a{character:s}b")
            self.assertEqual(escaped_string, f"a{escaped_character:s}b")

    def testEscapeStringWithoutPrintableCharacters(self):
        """Tests the EscapeString function without printable escape characters."""
        test_escaper = string_escaper.StringEscaper({"\t": "\\x09"})

        self.assertEqual(test_escaper.EscapeString("a/b"), "a/b")
        self.assertEqual(test_escaper.EscapeString("a\tb"), "a\\x09b")


if __name__ == "__main__":
    unittest.main()
