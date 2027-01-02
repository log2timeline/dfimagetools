#!/usr/bin/env python3
"""Tests for the helper to escape strings."""

import unittest

from dfimagetools import definitions
from dfimagetools import string_escaper

from tests import test_lib


class TestTranslationTable(dict):
    """Translation table that counts lookups for testing.

    Attributes:
      number_of_lookups (int): number of characters that were looked up.
    """

    def __init__(self, translation_table):
        """Initializes the test translation table.

        Args:
          translation_table (dict[int, str]): escaped representation per Unicode
              code point.
        """
        super().__init__(translation_table)
        self.number_of_lookups = 0

    def __getitem__(self, key):
        """Retrieves the escaped representation of a character.

        Args:
          key (int): Unicode code point.

        Returns:
          str: escaped representation.
        """
        self.number_of_lookups += 1
        return super().__getitem__(key)


class StringEscaperTest(test_lib.BaseTestCase):
    """Tests for the string escaper."""

    # pylint: disable=protected-access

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

    def testEscapeStringSkipsTranslation(self):
        """Tests the EscapeString function only translates when needed."""
        for escape_characters, unescaped_string, escaped_strings in (
            ({"/": "\\/", "\t": "\\x09"}, "file.txt", ("a/b", "a\tb")),
            ({"\t": "\\x09"}, "a/b", ("a\tb",)),
        ):
            test_escaper = string_escaper.StringEscaper(escape_characters)
            translation_table = TestTranslationTable(test_escaper._translation_table)
            test_escaper._translation_table = translation_table

            test_escaper.EscapeString(unescaped_string)
            self.assertEqual(translation_table.number_of_lookups, 0)

            for string in escaped_strings:
                translation_table.number_of_lookups = 0
                test_escaper.EscapeString(string)
                self.assertGreater(translation_table.number_of_lookups, 0)


if __name__ == "__main__":
    unittest.main()
