#!/usr/bin/env python3
"""Tests for the Windows Registry helpers."""

import io
import os
import unittest
from unittest import mock

from dfvfs.file_io import file_io as dfvfs_file_io
from dfvfs.lib import definitions as dfvfs_definitions
from dfvfs.path import factory as path_spec_factory

from dfimagetools import file_entry_lister
from dfimagetools import windows_registry

from tests import test_lib


class _CloseTrackingFile:
    """Fake file-like object tracking close() calls."""

    def __init__(self, data=b"", raise_on_read=False):
        """Initializes a close-tracking file-like object.

        Args:
          data (Optional[bytes]): initial bytes.
          raise_on_read (Optional[bool]): True to raise OSError on read().
        """
        super().__init__()
        self._buffer = io.BytesIO(data)
        self._raise_on_read = raise_on_read
        self.closed = False

    def read(self, size=-1):  # pylint: disable=invalid-name
        """Reads bytes from the buffer.

        Args:
          size (Optional[int]): number of bytes to read.

        Returns:
          bytes: bytes read.

        Raises:
          OSError: when raise_on_read is True.
        """
        if self._raise_on_read:
            raise OSError("read failed")
        return self._buffer.read(size)

    def close(self):  # pylint: disable=invalid-name
        """Marks the file-like object as closed."""
        self.closed = True


class _FakeDFVFSFileIO(dfvfs_file_io.FileIO):
    """Minimal dfvfs.FileIO subclass to test FileIO close handling."""

    # pylint: disable=super-init-not-called,abstract-method
    def __init__(self):
        """Initializes a fake dfvfs FileIO."""
        self.closed = False

    def close(self):  # pylint: disable=invalid-name
        """Marks as closed if called."""
        self.closed = True


class _FakePathResolver:
    """Fake Windows path resolver."""

    def __init__(self, path_spec):
        """Initializes a fake Windows path resolver.

        Args:
          path_spec (object): path spec to return from ResolvePath.
        """
        super().__init__()
        self._path_spec = path_spec

    def ResolvePath(self, path):
        """Resolves a path.

        Args:
          path (str): path, unused.

        Returns:
          object: configured path spec.
        """
        # pylint: disable=unused-argument
        return self._path_spec


class _FakeFileSystem:
    """Fake file system."""

    def __init__(self, file_object):
        """Initializes a fake file system.

        Args:
          file_object (object): file object to return.
        """
        super().__init__()
        self._file_object = file_object

    def GetFileObjectByPathSpec(self, path_spec):
        """Returns the configured file object.

        Args:
          path_spec (object): path specification, unused.

        Returns:
          object: file object or None.
        """
        # pylint: disable=unused-argument
        return self._file_object


class WindowsRegistryTest(test_lib.BaseTestCase):
    """Tests for the Windows Registry helpers."""

    # pylint: disable=protected-access

    def testCREGWindowsRegistryFileClose(self):
        """Tests the CREGWindowsRegistryFile.Close function."""
        registry_file = windows_registry.CREGWindowsRegistryFile()
        fake_backend = _CloseTrackingFile()
        non_dfvfs_file = _CloseTrackingFile()
        registry_file._creg_file = fake_backend
        registry_file._file_object = non_dfvfs_file

        registry_file.Close()
        self.assertTrue(fake_backend.closed)
        self.assertTrue(non_dfvfs_file.closed)
        self.assertIsNone(registry_file._file_object)

        # dfvfs.FileIO instances should not be closed by Close().
        fake_backend = _CloseTrackingFile()
        dfvfs_file = _FakeDFVFSFileIO()
        registry_file._creg_file = fake_backend
        registry_file._file_object = dfvfs_file

        registry_file.Close()
        self.assertTrue(fake_backend.closed)
        self.assertFalse(dfvfs_file.closed)
        self.assertIsNone(registry_file._file_object)

    def testREGFWindowsRegistryFileClose(self):
        """Tests the REGFWindowsRegistryFile.Close function."""
        registry_file = windows_registry.REGFWindowsRegistryFile()
        fake_backend = _CloseTrackingFile()
        non_dfvfs_file = _CloseTrackingFile()
        registry_file._regf_file = fake_backend
        registry_file._file_object = non_dfvfs_file

        registry_file.Close()
        self.assertTrue(fake_backend.closed)
        self.assertTrue(non_dfvfs_file.closed)
        self.assertIsNone(registry_file._file_object)

        fake_backend = _CloseTrackingFile()
        dfvfs_file = _FakeDFVFSFileIO()
        registry_file._regf_file = fake_backend
        registry_file._file_object = dfvfs_file

        registry_file.Close()
        self.assertTrue(fake_backend.closed)
        self.assertFalse(dfvfs_file.closed)
        self.assertIsNone(registry_file._file_object)

    def testStorageMediaImageWindowsRegistryFileReaderOpen(self):
        """Tests StorageMediaImageWindowsRegistryFileReader.Open."""
        # Path does not resolve.
        reader = windows_registry.StorageMediaImageWindowsRegistryFileReader(
            _FakeFileSystem(None), _FakePathResolver(None)
        )
        self.assertIsNone(reader.Open("C:\\Windows\\System32\\config\\SYSTEM"))

        # File object is None.
        reader = windows_registry.StorageMediaImageWindowsRegistryFileReader(
            _FakeFileSystem(None), _FakePathResolver(object())
        )
        self.assertIsNone(reader.Open("C:\\Windows\\System32\\config\\SYSTEM"))

        # OSError closes file_object and returns None.
        failing_file = _CloseTrackingFile(raise_on_read=True)
        reader = windows_registry.StorageMediaImageWindowsRegistryFileReader(
            _FakeFileSystem(failing_file), _FakePathResolver(object())
        )
        self.assertIsNone(reader.Open("C:\\Windows\\System32\\config\\SYSTEM"))
        self.assertTrue(failing_file.closed)

        # REGF signature selects REGFWindowsRegistryFile.
        regf_file = _CloseTrackingFile(data=b"regf1234")
        reader = windows_registry.StorageMediaImageWindowsRegistryFileReader(
            _FakeFileSystem(regf_file), _FakePathResolver(object())
        )
        with mock.patch.object(
            windows_registry.REGFWindowsRegistryFile, "Open", return_value=None
        ) as mock_open:
            opened = reader.Open("C:\\Windows\\System32\\config\\SYSTEM")
        self.assertIsInstance(opened, windows_registry.REGFWindowsRegistryFile)
        mock_open.assert_called_once_with(regf_file)

        # Non-REGF signature selects CREGWindowsRegistryFile.
        creg_file = _CloseTrackingFile(data=b"CREG1234")
        reader = windows_registry.StorageMediaImageWindowsRegistryFileReader(
            _FakeFileSystem(creg_file), _FakePathResolver(object())
        )
        with mock.patch.object(
            windows_registry.CREGWindowsRegistryFile, "Open", return_value=None
        ) as mock_open:
            opened = reader.Open("C:\\Windows\\SYSTEM.DAT")
        self.assertIsInstance(opened, windows_registry.CREGWindowsRegistryFile)
        mock_open.assert_called_once_with(creg_file)

    def testWindowsRegistryCollector(self):
        """Tests WindowsRegistryCollector with OS and image path specs."""
        with test_lib.TempDirectory() as temp_directory:
            os.makedirs(os.path.join(temp_directory, "Windows"))
            os_path_spec = path_spec_factory.Factory.NewPathSpec(
                dfvfs_definitions.TYPE_INDICATOR_OS, location=temp_directory
            )
            collector = windows_registry.WindowsRegistryCollector(
                os_path_spec, "C:\\Windows"
            )
            self.assertEqual(collector.CollectSystemEnvironmentVariables(), [])

        ntfs_path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(ntfs_path)

        lister = file_entry_lister.FileEntryLister()
        base_path_specs = lister.GetBasePathSpecs(ntfs_path)
        collector = windows_registry.WindowsRegistryCollector(
            base_path_specs[0], "C:\\Windows"
        )
        self.assertEqual(collector.CollectSystemEnvironmentVariables(), [])


if __name__ == "__main__":
    unittest.main()
