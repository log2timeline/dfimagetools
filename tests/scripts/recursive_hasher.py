#!/usr/bin/env python3
"""Tests for the recursive_hasher console script."""

import contextlib
import io
import sys
import unittest
from unittest import mock

from dfvfs.lib import errors as dfvfs_errors

from dfimagetools import file_entry_lister
from dfimagetools.scripts import recursive_hasher as recursive_hasher_script

from tests import test_lib


class RecursiveHasherScriptTest(test_lib.BaseTestCase):
    """Tests for the recursive_hasher console script."""

    def _RunMain(self, argv):
        """Runs recursive_hasher.Main() with patched sys.argv and captured output.

        Args:
          argv (list[str]): command line arguments excluding program name.

        Returns:
          tuple[int, str, str]: exit code, stdout, and stderr.
        """
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["recursive_hasher", *argv]),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = recursive_hasher_script.Main()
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
        self.assertIn(
            "02a2a6af2f1ecf4720d7d49d640f0d0a269a7ec733e41973bdd34f09dad0e252"
            "\t/passwords.txt",
            stdout,
        )

    def testMainWithNTFSImage(self):
        """Tests Main with ntfs.vhd."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        exit_code, stdout, _ = self._RunMain(["--no-aliases", path])
        self.assertEqual(exit_code, 0)
        self.assertIn("N/A (skipped)\t/p1/$BadClus:$Bad", stdout)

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
