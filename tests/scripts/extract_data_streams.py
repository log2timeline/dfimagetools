#!/usr/bin/env python3
"""Tests for the extract_data_streams console script."""

import contextlib
import io
import json
import os
import sys
import unittest
from unittest import mock

from dfvfs.lib import errors as dfvfs_errors

from dfimagetools import data_stream_writer
from dfimagetools import file_entry_lister
from dfimagetools import windows_registry
from dfimagetools.scripts import extract_data_streams

from tests import test_lib


class ExtractDataStreamsScriptTest(test_lib.BaseTestCase):
    """Tests for the extract_data_streams console script."""

    def _RunMain(self, argv):
        """Runs extract_data_streams.Main() with patched sys.argv and captured output.

        Args:
            argv (list[str]): command line arguments excluding program name.

        Returns:
            tuple[int, str, str]: exit code, stdout, and stderr.
        """
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["extract_data_streams", *argv]),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = extract_data_streams.Main()
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def testMainMissingSource(self):
        """Tests Main without a source argument."""
        exit_code, stdout, _ = self._RunMain([])
        self.assertEqual(exit_code, 1)
        self.assertIn("Source value is missing.", stdout)

    def testMainNoExtractionFilters(self):
        """Tests Main without any extraction filters."""
        exit_code, stdout, _ = self._RunMain(["dummy.raw"])
        self.assertEqual(exit_code, 1)
        self.assertIn("[ERROR] no extraction filters were specified.", stdout)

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

    def testMainTargetNotADirectory(self):
        """Tests Main when the target path is a file instead of a directory."""
        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            with open(target_path, "w", encoding="utf-8") as file_object:
                file_object.write("test")

            exit_code, stdout, _ = self._RunMain(
                ["--path", "/p1/testdir2/TestFile1", "-t", target_path, "dummy.raw"]
            )
        self.assertEqual(exit_code, 1)
        self.assertIn("[ERROR] target path is not a directory.", stdout)

    def testMainUnsupportedTimeFilter(self):
        """Tests Main with invalid time filter strings."""
        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")

            for time_filter in ("mtime,bad", "mtime,2019-13-45,2020-01-01"):
                exit_code, stdout, _ = self._RunMain(
                    ["--time-filter", time_filter, "-t", target_path, "dummy.raw"]
                )
                self.assertEqual(exit_code, 1)
                self.assertIn("[ERROR] unsupported time filter:", stdout)

    def testMainExtractWithPathAndDefaultTarget(self):
        """Tests Main with a path filter, partition override, and default target."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        with test_lib.TempDirectory() as temp_dir:
            with mock.patch.object(os, "getcwd", return_value=temp_dir):
                exit_code, stdout, _ = self._RunMain(
                    ["--path", "/p1/testdir2/TestFile1", "--partitions", "2", path]
                )
            self.assertEqual(exit_code, 0)
            self.assertIn(
                "[WARNING] partition specified in path filter will override "
                "--partitions command line argument.",
                stdout,
            )

            target_path = os.path.join(temp_dir, "ntfs.vhd.extracted")
            extracted_path = os.path.join(target_path, "p1", "testdir2", "TestFile1")
            self.assertTrue(os.path.isfile(extracted_path))
            self.assertTrue(os.path.isfile(os.path.join(target_path, "hashes.json")))

            # Re-running against the same target skips the existing destination.
            with self.assertLogs(level="WARNING") as log_context:
                exit_code, _, _ = self._RunMain(
                    ["--path", "/p1/testdir2/TestFile1", "-t", target_path, path]
                )
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                any(
                    "destination file already exists" in message
                    for message in log_context.output
                )
            )

    def testMainExtractWithFileEntryFilters(self):
        """Tests Main with extension, name, and time filters."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            exit_code, _, _ = self._RunMain(
                [
                    "--extension-filter",
                    "dat",
                    "--name-filter",
                    "file_hardlink1",
                    "--time-filter",
                    "mtime,2019-01-01,2020-01-01",
                    "-t",
                    target_path,
                    path,
                ]
            )
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                os.path.isfile(os.path.join(target_path, "p1", "file_hardlink1"))
            )

    def testMainExtractWithArtifactDefinitions(self):
        """Tests Main with artifact definitions, duplicates, and no-hashes."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        artifacts_dir = self._GetTestFilePath(["artifacts"])
        artifacts_file = self._GetTestFilePath(["artifacts", "artifacts.yaml"])
        ntfs_artifacts_file = self._GetTestFilePath(
            ["artifacts", "artifacts_ntfs.yaml"]
        )
        self._SkipIfPathNotExists(artifacts_file)
        self._SkipIfPathNotExists(ntfs_artifacts_file)

        # Deduplication with file artifact definitions and file custom definitions.
        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            with self.assertLogs(level="WARNING") as log_context:
                exit_code, _, _ = self._RunMain(
                    [
                        "--artifact-filters",
                        "TestNtfsHardlinks",
                        "--artifact-definitions",
                        artifacts_file,
                        "--custom-artifact-definitions",
                        ntfs_artifacts_file,
                        "-t",
                        target_path,
                        path,
                    ]
                )
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                any("duplicate of" in message for message in log_context.output)
            )
            with open(
                os.path.join(target_path, "hashes.json"), encoding="utf-8"
            ) as file_object:
                hashes = json.load(file_object)
            self.assertEqual(len(hashes), 1)
            self.assertEqual(len(hashes[0]["paths"]), 2)

        # Include duplicates without hashes (uses WriteDataStream directly) plus
        # default artifact definitions directory, directory custom definitions,
        # and Windows registry environment variable collection.
        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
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
                exit_code, _, _ = self._RunMain(
                    [
                        "--artifact-filters",
                        "TestNtfsHardlinks",
                        "--custom-artifact-definitions",
                        artifacts_dir,
                        "--include-duplicates",
                        "--no-hashes",
                        "-t",
                        target_path,
                        path,
                    ]
                )
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                os.path.isfile(os.path.join(target_path, "p1", "file_hardlink1"))
            )
            self.assertTrue(
                os.path.isfile(os.path.join(target_path, "p1", "testdir1", "testfile1"))
            )
            self.assertFalse(os.path.exists(os.path.join(target_path, "hashes.json")))

    def testMainArtifactFilterWithoutFindSpecs(self):
        """Tests Main when an artifact filter generates no find specifications."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        artifacts_dir = self._GetTestFilePath(["artifacts"])
        self._SkipIfPathNotExists(artifacts_dir)

        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            exit_code, stdout, _ = self._RunMain(
                [
                    "--artifact-filters",
                    "UndefinedArtifactName",
                    "--artifact-definitions",
                    artifacts_dir,
                    "-t",
                    target_path,
                    path,
                ]
            )
        self.assertEqual(exit_code, 1)
        self.assertIn("no corresponding find specifications were generated", stdout)

    def testMainStreamWriterErrors(self):
        """Tests Main when sanitizing, hashing, or writing a data stream fails."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            argv = ["--path", "/p1/testdir2/TestFile1", "-t", target_path, path]

            with (
                mock.patch.object(
                    data_stream_writer.DataStreamWriter,
                    "GetSanitizedPath",
                    side_effect=ValueError("bad path"),
                ),
                self.assertLogs(level="WARNING") as log_context,
            ):
                exit_code, _, _ = self._RunMain(argv)
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                any("bad path" in message for message in log_context.output)
            )

            with (
                mock.patch.object(
                    data_stream_writer.DataStreamWriter,
                    "CalculateHashAndReadData",
                    side_effect=OSError("read error"),
                ),
                self.assertLogs(level="WARNING") as log_context,
            ):
                exit_code, _, _ = self._RunMain(argv)
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                any("read error" in message for message in log_context.output)
            )

            with (
                mock.patch.object(
                    data_stream_writer.DataStreamWriter,
                    "WriteFileObject",
                    side_effect=OSError("write error"),
                ),
                self.assertLogs(level="WARNING") as log_context,
            ):
                exit_code, _, _ = self._RunMain(argv)
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                any("write error" in message for message in log_context.output)
            )

    def testMainNoBasePathSpecs(self):
        """Tests Main when no supported file system is found."""
        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            with mock.patch.object(
                file_entry_lister.FileEntryLister, "GetBasePathSpecs", return_value=[]
            ):
                exit_code, stdout, _ = self._RunMain(
                    ["--path", "/test", "-t", target_path, "dummy.raw"]
                )
        self.assertEqual(exit_code, 1)
        self.assertIn("No supported file system found in source.", stdout)

    def testMainScannerError(self):
        """Tests Main when GetBasePathSpecs raises ScannerError."""
        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            with mock.patch.object(
                file_entry_lister.FileEntryLister,
                "GetBasePathSpecs",
                side_effect=dfvfs_errors.ScannerError("scan failed"),
            ):
                exit_code, _, stderr = self._RunMain(
                    ["--path", "/test", "-t", target_path, "dummy.raw"]
                )
        self.assertEqual(exit_code, 1)
        self.assertIn("[ERROR] scan failed", stderr)

    def testMainUserAbort(self):
        """Tests Main when aborted by the user."""
        with test_lib.TempDirectory() as temp_dir:
            target_path = os.path.join(temp_dir, "target")
            with mock.patch.object(
                file_entry_lister.FileEntryLister,
                "GetBasePathSpecs",
                side_effect=dfvfs_errors.UserAbort(),
            ):
                exit_code, _, stderr = self._RunMain(
                    ["--path", "/test", "-t", target_path, "dummy.raw"]
                )
        self.assertEqual(exit_code, 1)
        self.assertIn("Aborted by user.", stderr)


if __name__ == "__main__":
    unittest.main()
