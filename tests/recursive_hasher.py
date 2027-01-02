#!/usr/bin/env python3
"""Tests for the helper to recursively calculate message digest hashes."""

import hashlib
import io
import unittest

from dfvfs.lib import errors as dfvfs_errors
from dfvfs.vfs import ntfs_attribute

from dfimagetools import file_entry_lister
from dfimagetools import recursive_hasher

from tests import test_lib


class _FakePathSpec:
    """Fake path specification."""

    def __init__(self, location=None, comparable="fake:location"):
        """Initializes a fake path specification.

        Args:
          location (Optional[str]): location.
          comparable (Optional[str]): comparable string.
        """
        super().__init__()
        self.comparable = comparable
        self.location = location


class _FakeDataStream:
    """Fake data stream."""

    def __init__(self, name=""):
        """Initializes a fake data stream.

        Args:
          name (Optional[str]): data stream name.
        """
        super().__init__()
        self.name = name


class _FakeExtendedAttribute(io.BytesIO):
    """Fake extended attribute supporting read()."""

    def __init__(self, name, data):
        """Initializes a fake extended attribute.

        Args:
          name (str): attribute name.
          data (bytes): attribute contents.
        """
        super().__init__(data)
        self.name = name


class _FailingReadFileObject:
    """Fake file-like object whose read() raises OSError."""

    def read(self, size=-1):  # pylint: disable=invalid-name
        """Raises OSError on read.

        Args:
          size (Optional[int]): number of bytes to read, unused.

        Raises:
          OSError: always.
        """
        # pylint: disable=unused-argument
        raise OSError("read error")


class _FakeFileSystem:
    """Fake file system."""

    def SplitPath(self, path):
        """Splits a path on '/'.

        Args:
          path (str): path.

        Returns:
          list[str]: path segments.
        """
        return [segment for segment in path.split("/") if segment]


class _FakeFileEntry:
    """Fake file entry for testing RecursiveHasher error and edge paths."""

    def __init__(
        self,
        location=None,
        data_streams=None,
        file_objects=None,
        attributes=None,
        is_device=False,
        is_pipe=False,
        is_socket=False,
        open_error=None,
        streams_error=None,
        attributes_error=None,
    ):
        """Initializes a fake file entry.

        Args:
          location (Optional[str]): path specification location.
          data_streams (Optional[list[_FakeDataStream]]): data streams.
          file_objects (Optional[dict[str, object]]): file objects by stream name.
          attributes (Optional[list[object]]): extended attributes.
          is_device (Optional[bool]): True if device.
          is_pipe (Optional[bool]): True if pipe.
          is_socket (Optional[bool]): True if socket.
          open_error (Optional[Exception]): exception raised by GetFileObject.
          streams_error (Optional[Exception]): exception raised by data_streams.
          attributes_error (Optional[Exception]): exception raised by attributes.
        """
        super().__init__()
        self._attributes = attributes or []
        self._attributes_error = attributes_error
        self._data_streams = data_streams if data_streams is not None else []
        self._file_objects = file_objects or {}
        self._file_system = _FakeFileSystem()
        self._is_device = is_device
        self._is_pipe = is_pipe
        self._is_socket = is_socket
        self._open_error = open_error
        self._streams_error = streams_error
        self.path_spec = _FakePathSpec(location=location)

    @property
    def attributes(self):
        """list[object]: extended attributes."""
        if self._attributes_error:
            raise self._attributes_error
        return self._attributes

    @property
    def data_streams(self):
        """list[_FakeDataStream]: data streams."""
        if self._streams_error:
            raise self._streams_error
        return self._data_streams

    def GetFileObject(self, data_stream_name=""):
        """Retrieves the file-like object for a data stream.

        Args:
          data_stream_name (Optional[str]): data stream name.

        Returns:
          object: file-like object or None.
        """
        if self._open_error:
            raise self._open_error
        return self._file_objects.get(data_stream_name)

    def GetFileSystem(self):
        """Retrieves the fake file system.

        Returns:
          _FakeFileSystem: fake file system.
        """
        return self._file_system

    def IsDevice(self):
        """Determines if the file entry is a device.

        Returns:
          bool: True if device.
        """
        return self._is_device

    def IsPipe(self):
        """Determines if the file entry is a pipe.

        Returns:
          bool: True if pipe.
        """
        return self._is_pipe

    def IsSocket(self):
        """Determines if the file entry is a socket.

        Returns:
          bool: True if socket.
        """
        return self._is_socket


class _FakeNTFSAttribute(ntfs_attribute.NTFSAttribute):
    """Fake NTFS attribute to verify NTFS attributes are skipped as xattrs."""

    # pylint: disable=super-init-not-called
    def __init__(self):
        """Initializes a fake NTFS attribute."""
        self.name = "ntfs_attr"


class _TestRecursiveHasher(recursive_hasher.RecursiveHasher):
    """Recursive hasher that keeps track of the lookup paths."""

    def __init__(self):
        """Initializes a recursive hasher."""
        super().__init__()
        self.lookup_paths = []

    def _GetLookupPath(self, file_entry, path_segments):
        """Retrieves a path to look up in the paths to ignore.

        Args:
          file_entry (dfvfs.FileEntry): file entry.
          path_segments (list[str]): path segments of the full path of the file
              entry.

        Returns:
          tuple[str]: lookup path represented as a tuple of path segments.
        """
        lookup_path = super()._GetLookupPath(file_entry, path_segments)
        self.lookup_paths.append(lookup_path)
        return lookup_path


class RecursiveHasherTest(test_lib.BaseTestCase):
    """Tests for the recursive hasher."""

    # pylint: disable=protected-access

    def testCalculateHashDataStream(self):
        """Tests the _CalculateHashDataStream function."""
        test_hasher = recursive_hasher.RecursiveHasher()
        path_spec = _FakePathSpec(location="/file.txt")

        data = b"hello world"
        digest = test_hasher._CalculateHashDataStream(path_spec, io.BytesIO(data), "")
        self.assertEqual(digest, hashlib.sha256(data).hexdigest())

        # OSError with default stream logs warning and returns N/A (error).
        with self.assertLogs(level="WARNING"):
            digest = test_hasher._CalculateHashDataStream(
                path_spec, _FailingReadFileObject(), ""
            )
        self.assertEqual(digest, "N/A (error)")

        # OSError with named data stream logs warning and returns N/A (error).
        with self.assertLogs(level="WARNING"):
            digest = test_hasher._CalculateHashDataStream(
                path_spec, _FailingReadFileObject(), "ads"
            )
        self.assertEqual(digest, "N/A (error)")

        # stop_on_error raises RuntimeError.
        stop_hasher = recursive_hasher.RecursiveHasher(stop_on_error=True)
        with self.assertRaises(RuntimeError):
            stop_hasher._CalculateHashDataStream(
                path_spec, _FailingReadFileObject(), "ads"
            )

    def testCalculateHashFileEntry(self):
        """Tests the _CalculateHashFileEntry function."""
        test_hasher = recursive_hasher.RecursiveHasher()

        # Devices, pipes and sockets are ignored.
        self.assertIsNone(
            test_hasher._CalculateHashFileEntry(_FakeFileEntry(is_device=True), "")
        )
        self.assertIsNone(
            test_hasher._CalculateHashFileEntry(_FakeFileEntry(is_pipe=True), "")
        )
        self.assertIsNone(
            test_hasher._CalculateHashFileEntry(_FakeFileEntry(is_socket=True), "")
        )

        # Missing file object returns None.
        self.assertIsNone(test_hasher._CalculateHashFileEntry(_FakeFileEntry(), ""))

        # OSError on GetFileObject returns N/A (error) or raises when stop_on_error.
        failing_entry = _FakeFileEntry(open_error=OSError("cannot open"))
        with self.assertLogs(level="WARNING"):
            result = test_hasher._CalculateHashFileEntry(failing_entry, "")
        self.assertEqual(result, "N/A (error)")

        stop_hasher = recursive_hasher.RecursiveHasher(stop_on_error=True)
        with self.assertRaises(RuntimeError):
            stop_hasher._CalculateHashFileEntry(failing_entry, "")

    def testGetDisplayPath(self):
        """Tests the _GetDisplayPath function."""
        test_hasher = recursive_hasher.RecursiveHasher()

        self.assertEqual(test_hasher._GetDisplayPath([""], None), "/")
        self.assertEqual(
            test_hasher._GetDisplayPath(["", "dir", "file.txt"], ""),
            "/dir/file.txt",
        )
        self.assertEqual(
            test_hasher._GetDisplayPath(["", "a:b", "c/d"], "stream:1"),
            "/a\\:b/c\\/d:stream\\:1",
        )
        self.assertEqual(
            test_hasher._GetDisplayPath(["", "a\\b", "c|d", "e\tf"], None),
            "/a\\\\b/c|d/e\\x09f",
        )

    def testGetLookupPath(self):
        """Tests the _GetLookupPath function."""
        test_hasher = recursive_hasher.RecursiveHasher()

        file_entry = _FakeFileEntry(location="/dir/file.txt")
        lookup_path = test_hasher._GetLookupPath(
            file_entry, ["", "p1", "dir", "file.txt"]
        )
        self.assertEqual(lookup_path, ("dir", "file.txt"))

        # Without location the path segments are used.
        file_entry = _FakeFileEntry(location=None)
        lookup_path = test_hasher._GetLookupPath(file_entry, ["", "dir", "file.txt"])
        self.assertEqual(lookup_path, ("dir", "file.txt"))

    def testCalculateHashesFileEntry(self):
        """Tests the CalculateHashesFileEntry function on ntfs.vhd."""
        path = self._GetTestFilePath(["ntfs.vhd"])
        self._SkipIfPathNotExists(path)

        test_lister = file_entry_lister.FileEntryLister()
        base_path_specs = test_lister.GetBasePathSpecs(path)
        test_hasher = _TestRecursiveHasher()

        hash_values = {}
        for file_entry, path_segments in test_lister.ListFileEntries(base_path_specs):
            for display_path, hash_value in test_hasher.CalculateHashesFileEntry(
                file_entry, path_segments
            ):
                hash_values[display_path] = hash_value

        self.assertEqual(len(hash_values), 35)
        self.assertEqual(hash_values.get("/p1/$BadClus:$Bad"), "N/A (skipped)")
        self.assertEqual(
            hash_values.get("/p1/$BadClus"),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        )
        self.assertEqual(
            hash_values.get("/p1/testdir1/testfile1"),
            "030a89d2fee52cf92a303025ea17ac1b9b1f37a4ce7d83f856c9504ae1678d1a",
        )

        # The lookup path is only determined for the $Bad data stream.
        self.assertEqual(test_hasher.lookup_paths, [("$BadClus",)])

    def testCalculateHashesFileEntryWithBadDataStreamOfOtherFile(self):
        """Tests CalculateHashesFileEntry with a $Bad data stream of another file."""
        data = b"hello world"
        file_entry = _FakeFileEntry(
            location="/dir/$BadClus",
            data_streams=[_FakeDataStream("$Bad")],
            file_objects={"$Bad": io.BytesIO(data)},
        )
        test_hasher = recursive_hasher.RecursiveHasher()
        results = list(
            test_hasher.CalculateHashesFileEntry(file_entry, ["", "dir", "$BadClus"])
        )
        self.assertEqual(
            results, [("/dir/$BadClus:$Bad", hashlib.sha256(data).hexdigest())]
        )

    def testCalculateHashesFileEntryWithoutLocationAndWithErrors(self):
        """Tests CalculateHashesFileEntry fallback lookup path and error handling."""
        # Without location, lookup_path uses path_segments[1:].
        bad_entry = _FakeFileEntry(
            location=None,
            data_streams=[_FakeDataStream("$Bad")],
        )
        test_hasher = recursive_hasher.RecursiveHasher()
        results = list(
            test_hasher.CalculateHashesFileEntry(bad_entry, ["", "$BadClus"])
        )
        self.assertEqual(results, [("/$BadClus:$Bad", "N/A (skipped)")])

        # Error traversing data_streams.
        streams_err_entry = _FakeFileEntry(
            location="/broken",
            streams_error=dfvfs_errors.BackEndError("bad streams"),
        )
        with self.assertLogs(level="WARNING"):
            results = list(
                test_hasher.CalculateHashesFileEntry(streams_err_entry, ["", "broken"])
            )
        self.assertEqual(results, [("/broken", "N/A (error)")])

        stop_hasher = recursive_hasher.RecursiveHasher(stop_on_error=True)
        with self.assertRaises(RuntimeError):
            list(
                stop_hasher.CalculateHashesFileEntry(streams_err_entry, ["", "broken"])
            )

    def testCalculateHashesFileEntryWithExtendedAttributes(self):
        """Tests CalculateHashesFileEntry with extended attributes."""
        xattr_data = b"xattr-bytes"
        file_entry = _FakeFileEntry(
            location="/file.txt",
            data_streams=[],
            attributes=[
                _FakeNTFSAttribute(),
                _FakeExtendedAttribute("user.test", xattr_data),
            ],
        )
        test_hasher = recursive_hasher.RecursiveHasher(include_extended_attributes=True)
        results = list(
            test_hasher.CalculateHashesFileEntry(file_entry, ["", "file.txt"])
        )
        self.assertEqual(
            results,
            [("/file.txt:user.test", hashlib.sha256(xattr_data).hexdigest())],
        )

        # Error traversing extended attributes.
        attr_err_entry = _FakeFileEntry(
            location="/file.txt",
            data_streams=[],
            attributes_error=dfvfs_errors.BackEndError("bad xattr"),
        )
        with self.assertLogs(level="WARNING"):
            results = list(
                test_hasher.CalculateHashesFileEntry(attr_err_entry, ["", "file.txt"])
            )
        self.assertEqual(results, [("/file.txt", "N/A (error)")])

        stop_hasher = recursive_hasher.RecursiveHasher(
            include_extended_attributes=True, stop_on_error=True
        )
        with self.assertRaises(RuntimeError):
            list(stop_hasher.CalculateHashesFileEntry(attr_err_entry, ["", "file.txt"]))


if __name__ == "__main__":
    unittest.main()
