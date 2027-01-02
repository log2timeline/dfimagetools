#!/usr/bin/env python3
"""Tests for the list_file_entries console script."""

import contextlib
import io
import os
import sys
import unittest
from unittest import mock

from dfvfs.lib import errors as dfvfs_errors

from dfimagetools import file_entry_lister
from dfimagetools import windows_registry
from dfimagetools.scripts import list_file_entries

from tests import test_lib


class ListFileEntriesScriptTest(test_lib.BaseTestCase):
    """Tests for the list_file_entries console script."""

    def _RunMain(self, argv):
        """Runs list_file_entries.Main() with patched sys.argv and captured output.

        Args:
            argv (list[str]): command line arguments excluding program name.

        Returns:
            tuple[int, str, str]: exit code, stdout, and stderr.
        """
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["list_file_entries", *argv]),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = list_file_entries.Main()
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def testMainMissingSource(self):
        """Tests Main without a source argument."""
        exit_code, stdout, _ = self._RunMain([])
        self.assertEqual(exit_code, 1)
        self.assertIn("Source value is missing.", stdout)

    def testMainUnsupportedOutputFormat(self):
        """Tests Main with an unsupported output format."""
        exit_code, stdout, _ = self._RunMain(["--output-format", "csv", "dummy.raw"])
        self.assertEqual(exit_code, 1)
        self.assertIn("Unsupported output format: csv.", stdout)

    def testMainArtifactFiltersWithoutDefinitions(self):
        """Tests Main when artifact filters have no available definitions."""
        with mock.patch.object(os.path, "exists", return_value=False):
            exit_code, stdout, _ = self._RunMain(
                ["--artifact-filters", "TestNtfsTestDir2", "dummy.raw"]
            )
        self.assertEqual(exit_code, 1)
        self.assertIn(
            "[ERROR] artifact filters were specified but no paths to artifact "
            "definitions were provided.",
            stdout,
        )

    def testMainWithNTFSImage(self):
        """Tests Main listing entries from ntfs.vhd."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        exit_code, stdout, _ = self._RunMain(["--no-aliases", path])
        self.assertEqual(exit_code, 0)
        self.assertIn("# extended bodyfile 3 format", stdout)
        self.assertIn("|/p1/testdir2/TestFile1|", stdout)

    def testMainWithArtifactDefinitionsDirectoryAndFile(self):
        """Tests Main with artifact definitions from a directory and from files."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        artifacts_dir = self._GetTestFilePath(["artifacts"])
        artifacts_file = self._GetTestFilePath(["artifacts", "artifacts.yaml"])
        ntfs_artifacts_file = self._GetTestFilePath(
            ["artifacts", "artifacts_ntfs.yaml"]
        )
        self._SkipIfPathNotExists(artifacts_file)
        self._SkipIfPathNotExists(ntfs_artifacts_file)

        # Single files for both --artifact-definitions and
        # --custom-artifact-definitions.
        exit_code, stdout, _ = self._RunMain(
            [
                "--artifact-filters",
                "TestNtfsTestDir2",
                "--artifact-definitions",
                artifacts_file,
                "--custom-artifact-definitions",
                ntfs_artifacts_file,
                "--use-original-md5",
                path,
            ]
        )
        self.assertEqual(exit_code, 0)
        self.assertIn("TestFile1", stdout)

        # Default artifact definitions directory and directory for
        # --custom-artifact-definitions, plus Windows directory collection.
        with (
            mock.patch.object(
                file_entry_lister.FileEntryLister,
                "GetWindowsDirectory",
                return_value="/Windows",
            ),
            mock.patch.object(
                windows_registry.WindowsRegistryCollector,
                "CollectSystemEnvironmentVariables",
                return_value=[],
            ),
        ):
            exit_code, stdout, _ = self._RunMain(
                [
                    "--artifact-filters",
                    "TestNtfsTestDir2",
                    "--custom-artifact-definitions",
                    artifacts_dir,
                    path,
                ]
            )
        self.assertEqual(exit_code, 0)
        self.assertIn("TestFile1", stdout)

    def testMainArtifactFilterWithoutFindSpecs(self):
        """Tests Main when an artifact filter generates no find specifications."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        artifacts_dir = self._GetTestFilePath(["artifacts"])
        self._SkipIfPathNotExists(artifacts_dir)

        exit_code, stdout, _ = self._RunMain(
            [
                "--artifact-filters",
                "UndefinedArtifactName",
                "--artifact-definitions",
                artifacts_dir,
                path,
            ]
        )
        self.assertEqual(exit_code, 1)
        self.assertIn("no corresponding file system find specifications", stdout)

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
