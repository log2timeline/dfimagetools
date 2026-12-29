#!/usr/bin/env python3
"""Tests for the map_extents console script."""

import contextlib
import io
import sys
import unittest
from unittest import mock

from dfvfs.lib import errors as dfvfs_errors

from dfimagetools import file_entry_lister
from dfimagetools.scripts import map_extents

from tests import test_lib


class MapExtentsScriptTest(test_lib.BaseTestCase):
    """Tests for the map_extents console script."""

    def _RunMain(self, argv):
        """Runs map_extents.Main() with patched sys.argv and captured output.

        Args:
          argv (list[str]): command line arguments excluding program name.

        Returns:
          tuple[int, str, str]: exit code, stdout, and stderr.
        """
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["map_extents", *argv]),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = map_extents.Main()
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
        self.assertIn("Start offset\tEnd offset\tExtent type\tPath hint", stdout)
        self.assertIn("FILE_CONTENT\t/passwords.txt", stdout)

    def testMainWithNTFSImage(self):
        """Tests Main with ntfs.vhd including named ADS and WOF skip."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        exit_code, stdout, _ = self._RunMain([path])
        self.assertEqual(exit_code, 0)
        self.assertIn("DATA_STREAM\t/p1/$Secure:$SDS", stdout)
        self.assertNotIn("WofCompressedData", stdout)

    def testMainNoBasePathSpecs(self):
        """Tests Main when no supported file system is found."""
        with mock.patch.object(
            file_entry_lister.FileEntryLister, "GetBasePathSpecs", return_value=[]
        ):
            exit_code, stdout, _ = self._RunMain(["dummy.raw"])
        self.assertEqual(exit_code, 1)
        self.assertIn("No supported file system found in source.", stdout)

    def testMainScannerError(self):
        """Tests Main when GetBasePathSpecs raises ScannerError."""
        with mock.patch.object(
            file_entry_lister.FileEntryLister,
            "GetBasePathSpecs",
            side_effect=dfvfs_errors.ScannerError("scan failed"),
        ):
            exit_code, _, stderr = self._RunMain(["dummy.raw"])
        self.assertEqual(exit_code, 1)
        self.assertIn("[ERROR] scan failed", stderr)

    def testMainUserAbort(self):
        """Tests Main when aborted by the user."""
        with mock.patch.object(
            file_entry_lister.FileEntryLister,
            "GetBasePathSpecs",
            side_effect=dfvfs_errors.UserAbort(),
        ):
            exit_code, _, stderr = self._RunMain(["dummy.raw"])
        self.assertEqual(exit_code, 1)
        self.assertIn("Aborted by user.", stderr)


if __name__ == "__main__":
    unittest.main()
