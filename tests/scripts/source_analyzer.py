#!/usr/bin/env python3
"""Tests for the source_analyzer console script."""

import contextlib
import io
import sys
import unittest
from unittest import mock

from dfvfs.lib import errors as dfvfs_errors

from dfimagetools import source_analyzer
from dfimagetools.scripts import source_analyzer as source_analyzer_script

from tests import test_lib


class SourceAnalyzerScriptTest(test_lib.BaseTestCase):
    """Tests for the source_analyzer console script."""

    def _RunMain(self, argv):
        """Runs source_analyzer.Main() with patched sys.argv and captured output.

        Args:
          argv (list[str]): command line arguments excluding program name.

        Returns:
          tuple[int, str, str]: exit code, stdout, and stderr.
        """
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["source_analyzer", *argv]),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = source_analyzer_script.Main()
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def testMainMissingSource(self):
        """Tests Main without a source argument."""
        exit_code, stdout, _ = self._RunMain([])
        self.assertEqual(exit_code, 1)
        self.assertIn("Source value is missing.", stdout)

    def testMainWithEXTImage(self):
        """Tests Main with image.qcow2."""
        path = self._GetTestFilePath(["image.qcow2"])
        self._SkipIfPathNotExists(path)

        exit_code, stdout, _ = self._RunMain([path])
        self.assertEqual(exit_code, 0)
        self.assertIn("Source type\t\t: storage media image", stdout)
        self.assertIn("QCOW:", stdout)
        self.assertIn("Completed.", stdout)

    def testMainNoAutoRecurse(self):
        """Tests Main with --no-auto-recurse."""
        path = self._GetTestFilePath(["image.qcow2"])
        self._SkipIfPathNotExists(path)

        exit_code, stdout, _ = self._RunMain(["--no-auto-recurse", path])
        self.assertEqual(exit_code, 0)
        self.assertIn("Scan step: 0", stdout)
        self.assertIn("Scan step: 1", stdout)
        self.assertIn("Completed.", stdout)

    def testMainUserAbort(self):
        """Tests Main when aborted by the user."""
        with mock.patch.object(
            source_analyzer.SourceAnalyzer,
            "Analyze",
            side_effect=dfvfs_errors.UserAbort(),
        ):
            exit_code, stdout, _ = self._RunMain(["dummy.raw"])
        self.assertEqual(exit_code, 1)
        self.assertIn("Aborted by user.", stdout)


if __name__ == "__main__":
    unittest.main()
