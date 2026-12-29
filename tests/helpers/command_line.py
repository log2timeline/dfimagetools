#!/usr/bin/env python3
"""Tests for the command line argument helper functions."""

import argparse
import unittest

from dfvfs.lib import definitions as dfvfs_definitions

from dfimagetools.helpers import command_line

from tests import test_lib


class CommandLineHelpersTest(test_lib.BaseTestCase):
    """Tests for the command line argument helper functions."""

    def setUp(self):
        """Saves dfVFS preferred NTFS back-end before each test."""
        self._preferred_ntfs = dfvfs_definitions.PREFERRED_NTFS_BACK_END

    def tearDown(self):
        """Restores dfVFS preferred NTFS back-end after each test."""
        dfvfs_definitions.PREFERRED_NTFS_BACK_END = self._preferred_ntfs

    def testAddStorageMediaImageCLIArguments(self):
        """Tests the AddStorageMediaImageCLIArguments function."""
        argument_parser = argparse.ArgumentParser()
        command_line.AddStorageMediaImageCLIArguments(argument_parser)

        options = argument_parser.parse_args(
            [
                "--back-end",
                "NTFS",
                "--credential",
                "password:secret",
                "--partitions",
                "1,3",
                "--snapshots",
                "all",
                "--volumes",
                "1..2",
            ]
        )
        self.assertEqual(options.back_end, "NTFS")
        self.assertEqual(options.credentials, ["password:secret"])
        self.assertEqual(options.partitions, "1,3")
        self.assertEqual(options.snapshots, "all")
        self.assertEqual(options.volumes, "1..2")

    def testParseStorageMediaImageCLIArguments(self):
        """Tests the ParseStorageMediaImageCLIArguments function."""
        options = argparse.Namespace(
            back_end="NTFS",
            credentials=["password:BDE-test", "key_data:00ff"],
            partitions="1",
            snapshots="1",
            volumes="1",
        )

        mediator, volume_scanner_options = (
            command_line.ParseStorageMediaImageCLIArguments(options)
        )
        self.assertIsNotNone(mediator)
        self.assertEqual(
            volume_scanner_options.credentials,
            [("password", "BDE-test"), ("key_data", b"\x00\xff")],
        )
        self.assertEqual(volume_scanner_options.partitions, [1])
        self.assertEqual(volume_scanner_options.snapshots, [1])
        self.assertEqual(volume_scanner_options.volumes, [1])

    def testParseStorageMediaImageCLIArgumentsSnapshotsNone(self):
        """Tests ParseStorageMediaImageCLIArguments with snapshots='none'."""
        options = argparse.Namespace(snapshots="none")

        _, volume_scanner_options = command_line.ParseStorageMediaImageCLIArguments(
            options
        )
        self.assertEqual(volume_scanner_options.snapshots, ["none"])

    def testParseStorageMediaImageCLIArgumentsInvalidCredentials(self):
        """Tests ParseStorageMediaImageCLIArguments with invalid credentials."""
        # Missing separator or data.
        options = argparse.Namespace(credentials=["password"])
        with self.assertRaises(RuntimeError):
            command_line.ParseStorageMediaImageCLIArguments(options)

        options = argparse.Namespace(credentials=["password:"])
        with self.assertRaises(RuntimeError):
            command_line.ParseStorageMediaImageCLIArguments(options)

        # Unsupported credential type.
        options = argparse.Namespace(credentials=["unknown:secret"])
        with self.assertRaises(RuntimeError):
            command_line.ParseStorageMediaImageCLIArguments(options)

        # Key data with non-hexadecimal digits.
        options = argparse.Namespace(credentials=["key_data:zz"])
        with self.assertRaises(RuntimeError):
            command_line.ParseStorageMediaImageCLIArguments(options)

        # Key data with an odd number of hexadecimal digits.
        options = argparse.Namespace(credentials=["key_data:abc"])
        with self.assertRaises(RuntimeError):
            command_line.ParseStorageMediaImageCLIArguments(options)


if __name__ == "__main__":
    unittest.main()
