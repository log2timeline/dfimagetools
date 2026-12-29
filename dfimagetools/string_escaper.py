"""Helper to escape strings."""

import re


class StringEscaper:
    """String escaper."""

    def __init__(self, escape_characters):
        """Initializes a string escaper.

        Args:
          escape_characters (dict[str|int, str]): escaped representation per
              character or Unicode code point.
        """
        super().__init__()
        self._translation_table = str.maketrans(escape_characters)

        # Printable characters that need to be escaped, which are used to
        # determine if a printable string can be returned without translation.
        printable_characters = "".join(
            chr(character)
            for character in self._translation_table
            if chr(character).isprintable()
        )
        self._printable_characters_regex = None
        if printable_characters:
            self._printable_characters_regex = re.compile(
                f"[{re.escape(printable_characters):s}]"
            )

    def EscapeString(self, string):
        """Escapes a string.

        Args:
          string (str): string to escape.

        Returns:
          str: escaped string.
        """
        if string.isprintable() and (
            not self._printable_characters_regex
            or not self._printable_characters_regex.search(string)
        ):
            return string

        return string.translate(self._translation_table)
