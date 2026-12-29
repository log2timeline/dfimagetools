#!/usr/bin/env python3
"""Tests for the helper to list file entries."""

import os
import unittest
from unittest import mock

from dfvfs.helpers import file_system_searcher
from dfvfs.lib import definitions as dfvfs_definitions
from dfvfs.lib import errors as dfvfs_errors
from dfvfs.resolver import resolver
from dfvfs.path import factory as path_spec_factory
from dfvfs.volume import factory as dfvfs_volume_system_factory

from dfimagetools import file_entry_lister

from tests import test_lib


class FileEntryListerTest(test_lib.BaseTestCase):
    """Tests for the file entry lister."""

    # pylint: disable=protected-access

    def testListFileEntry(self):
        """Tests the _ListFileEntry function."""
        path = self._GetTestFilePath(["image.qcow2"])
        self._SkipIfPathNotExists(path)

        test_lister = file_entry_lister.FileEntryLister()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_OS, location=path
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_QCOW, parent=path_spec
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=path_spec,
        )

        file_system = resolver.Resolver.OpenFileSystem(path_spec)
        file_entry = resolver.Resolver.OpenFileEntry(path_spec)

        file_entries = list(test_lister._ListFileEntry(file_system, file_entry, [""]))

        self.assertEqual(len(file_entries), 1)

        expected_path_segments = [["", "passwords.txt"]]

        path_segments = [segments for _, segments in file_entries]
        self.assertEqual(path_segments, expected_path_segments)

    def testGetBasePathSpecs(self):
        """Tests the GetBasePathSpecs function."""
        path = self._GetTestFilePath(["image.qcow2"])
        self._SkipIfPathNotExists(path)

        test_lister = file_entry_lister.FileEntryLister()

        expected_path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_OS, location=path
        )
        expected_path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_QCOW, parent=expected_path_spec
        )
        expected_path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.PREFERRED_EXT_BACK_END,
            location="/",
            parent=expected_path_spec,
        )

        base_path_specs = test_lister.GetBasePathSpecs(path)
        self.assertEqual(base_path_specs, [expected_path_spec])

    def testListFileEntries(self):
        """Tests the ListFileEntries function."""
        path = self._GetTestFilePath(["image.qcow2"])
        self._SkipIfPathNotExists(path)

        test_lister = file_entry_lister.FileEntryLister()

        base_path_specs = test_lister.GetBasePathSpecs(path)
        file_entries = list(test_lister.ListFileEntries(base_path_specs))

        self.assertEqual(len(file_entries), 6)

        expected_path_segments = [
            [""],
            ["", "lost+found"],
            ["", "a_directory"],
            ["", "a_directory", "another_file"],
            ["", "a_directory", "a_file"],
            ["", "passwords.txt"],
        ]

        if dfvfs_definitions.PREFERRED_EXT_BACK_END == (
            dfvfs_definitions.TYPE_INDICATOR_TSK
        ):
            expected_path_segments.append(["", "$OrphanFiles"])

        path_segments = [segments for _, segments in file_entries]

        self.assertEqual(len(path_segments), len(expected_path_segments))
        self.assertEqual(path_segments, expected_path_segments)

    def testListFileEntriesWithMissingBasePathSpec(self):
        """Tests the ListFileEntries function with a missing base path spec."""
        path = self._GetTestFilePath(["image.qcow2"])
        self._SkipIfPathNotExists(path)

        test_lister = file_entry_lister.FileEntryLister()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_OS, location=path
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_QCOW, parent=path_spec
        )
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_TSK,
            location="/bogus.txt",
            parent=path_spec,
        )
        existing_path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=path_spec,
        )

        # A base path specification that cannot be opened should not stop
        # the listing of the base path specifications that follow it.
        with self.assertLogs(level="WARNING"):
            file_entries = list(
                test_lister.ListFileEntries([missing_path_spec, existing_path_spec])
            )

        expected_path_segments = [["", "passwords.txt"]]

        path_segments = [segments for _, segments in file_entries]
        self.assertEqual(path_segments, expected_path_segments)

    def testListFileEntriesWithFindSpecs(self):
        """Tests the ListFileEntriesWithFindSpecs function."""
        path = self._GetTestFilePath(["image.qcow2"])
        self._SkipIfPathNotExists(path)

        test_lister = file_entry_lister.FileEntryLister()

        base_path_specs = test_lister.GetBasePathSpecs(path)
        find_specs = [
            file_system_searcher.FindSpec(
                case_sensitive=False,
                location_glob="/a_directory/*",
                location_separator="/",
            )
        ]
        file_entries = list(
            test_lister.ListFileEntriesWithFindSpecs(base_path_specs, find_specs)
        )

        self.assertEqual(len(file_entries), 2)

        file_entry_names = sorted(file_entry.name for file_entry, _ in file_entries)
        self.assertEqual(file_entry_names, ["a_file", "another_file"])

        path_segments = sorted(segments for _, segments in file_entries)
        expected_path_segments = [
            ["", "a_directory", "a_file"],
            ["", "a_directory", "another_file"],
        ]
        self.assertEqual(path_segments, expected_path_segments)

    def testGetBasePathSegments(self):
        """Tests the _GetBasePathSegments function."""
        root_os = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_OS, location="/image.raw"
        )
        raw_ps = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_RAW, parent=root_os
        )

        # Encrypted volume indicators.
        bde_ps = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_BDE, parent=raw_ps
        )
        luksde_ps = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_LUKSDE, parent=raw_ps
        )
        apm_ps = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_APM, location="/p1", parent=raw_ps
        )
        gpt_ps = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_GPT, location="/p1", parent=raw_ps
        )
        lvm_ps = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_LVM, location="/lvm1", parent=raw_ps
        )

        test_lister = file_entry_lister.FileEntryLister(use_aliases=False)
        self.assertEqual(
            test_lister._GetBasePathSegments(bde_ps),
            ["", dfvfs_definitions.TYPE_INDICATOR_BDE],
        )
        self.assertEqual(
            test_lister._GetBasePathSegments(luksde_ps),
            ["", dfvfs_definitions.TYPE_INDICATOR_LUKSDE],
        )
        self.assertEqual(test_lister._GetBasePathSegments(apm_ps), ["", "p1"])
        self.assertEqual(test_lister._GetBasePathSegments(gpt_ps), ["", "p1"])
        self.assertEqual(test_lister._GetBasePathSegments(lvm_ps), ["", "lvm1"])

        # Aliased volume systems (GPT and LVM).
        fake_attr = mock.Mock(value="1234-5678")
        fake_volume = mock.Mock()
        fake_volume.GetAttribute.return_value = fake_attr
        fake_volume_system = mock.Mock(VOLUME_IDENTIFIER_PREFIX="lvm")
        fake_volume_system.GetVolumeByIdentifier.return_value = fake_volume

        aliased_lister = file_entry_lister.FileEntryLister(use_aliases=True)
        with mock.patch.object(
            dfvfs_volume_system_factory.Factory,
            "NewVolumeSystem",
            return_value=fake_volume_system,
        ):
            self.assertEqual(
                aliased_lister._GetBasePathSegments(gpt_ps), ["", "gpt{1234-5678}"]
            )
            self.assertEqual(
                aliased_lister._GetBasePathSegments(lvm_ps), ["", "lvm{1234-5678}"]
            )

    def testGetBasePathSegmentsVSS(self):
        """Tests the _GetBasePathSegments function with VSS snapshots."""
        test_lister = file_entry_lister.FileEntryLister()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_OS, location="/vss.raw"
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_RAW, parent=path_spec
        )

        vss1_path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_VSHADOW,
            location="/vss1",
            parent=path_spec,
            store_index=0,
        )
        vss2_path_spec = path_spec_factory.Factory.NewPathSpec(
            dfvfs_definitions.TYPE_INDICATOR_VSHADOW,
            location="/vss2",
            parent=path_spec,
            store_index=1,
        )

        # The path segments of the file entries in a VSS snapshot should be
        # distinct from those in the current volume and other snapshots.
        path_segments = test_lister._GetBasePathSegments(path_spec)
        self.assertEqual(path_segments, [""])

        path_segments = test_lister._GetBasePathSegments(vss1_path_spec)
        self.assertEqual(path_segments, ["", "vss1"])

        path_segments = test_lister._GetBasePathSegments(vss2_path_spec)
        self.assertEqual(path_segments, ["", "vss2"])

    def testListFileEntryBackEndError(self):
        """Tests _ListFileEntry when sub_file_entries raises BackEndError."""
        fake_entry = mock.Mock()
        fake_entry.IsRoot.return_value = False
        fake_entry.IsFile.return_value = True
        fake_entry.name = "bad_dir"
        fake_entry.path_spec.comparable = "fake:bad_dir"
        type(fake_entry).sub_file_entries = mock.PropertyMock(
            side_effect=dfvfs_errors.BackEndError("corrupt dir")
        )

        test_lister = file_entry_lister.FileEntryLister()
        with self.assertLogs(level="WARNING"):
            entries = list(test_lister._ListFileEntry(None, fake_entry, [""]))
        self.assertEqual(len(entries), 1)

        stop_lister = file_entry_lister.FileEntryLister(stop_on_error=True)
        with self.assertRaises(RuntimeError):
            list(stop_lister._ListFileEntry(None, fake_entry, [""]))

    def testGetWindowsDirectory(self):
        """Tests the GetWindowsDirectory function."""
        with test_lib.TempDirectory() as temp_directory:
            os_path_spec = path_spec_factory.Factory.NewPathSpec(
                dfvfs_definitions.TYPE_INDICATOR_OS, location=temp_directory
            )
            test_lister = file_entry_lister.FileEntryLister()
            self.assertIsNone(test_lister.GetWindowsDirectory(os_path_spec))

            os.makedirs(os.path.join(temp_directory, "Windows"))
            self.assertEqual(
                test_lister.GetWindowsDirectory(os_path_spec), "C:\\Windows"
            )

        ntfs_path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(ntfs_path)
        test_lister = file_entry_lister.FileEntryLister()
        base_path_specs = test_lister.GetBasePathSpecs(ntfs_path)
        self.assertIsNone(test_lister.GetWindowsDirectory(base_path_specs[0]))

    def testListFileEntriesWithOSDirectoryAndMissingBasePath(self):
        """Tests ListFileEntries with OS directory and missing base path spec."""
        with test_lib.TempDirectory() as temp_directory:
            file_path = os.path.join(temp_directory, "sample.txt")
            with open(file_path, "wb") as file_object:
                file_object.write(b"abc")

            os_path_spec = path_spec_factory.Factory.NewPathSpec(
                dfvfs_definitions.TYPE_INDICATOR_OS, location=temp_directory
            )
            test_lister = file_entry_lister.FileEntryLister()
            entries = list(test_lister.ListFileEntries([os_path_spec]))
            names = [entry.name for entry, _ in entries]
            self.assertIn("sample.txt", names)

            find_specs = [
                file_system_searcher.FindSpec(
                    case_sensitive=False,
                    location_glob="/*.txt",
                    location_separator="/",
                )
            ]
            found = list(
                test_lister.ListFileEntriesWithFindSpecs([os_path_spec], find_specs)
            )
            self.assertEqual([entry.name for entry, _ in found], ["sample.txt"])

            missing_path_spec = path_spec_factory.Factory.NewPathSpec(
                dfvfs_definitions.TYPE_INDICATOR_OS,
                location=os.path.join(temp_directory, "does_not_exist"),
            )
            with self.assertLogs(level="WARNING"):
                entries = list(test_lister.ListFileEntries([missing_path_spec]))
            self.assertEqual(entries, [])

            stop_lister = file_entry_lister.FileEntryLister(stop_on_error=True)
            with self.assertRaises(RuntimeError):
                list(stop_lister.ListFileEntries([missing_path_spec]))


if __name__ == "__main__":
    unittest.main()
