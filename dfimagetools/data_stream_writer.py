"""Helper to write data streams."""

import hashlib
import os

from dfimagetools import definitions


class DataStreamWriter:
    """Data stream writer."""

    # Class constant that defines the default read buffer size.
    _READ_BUFFER_SIZE = 16 * 1024 * 1024

    # Class constant that defines path traversal segments such as
    # "." or ".." that are replaced with the replacement string.
    _TRAVERSAL_SEGMENT_REPLACEMENT = "_"

    _INVALID_PATH_CHARACTERS = [
        os.path.sep,
        "/",
        "\\",
        "!",
        "$",
        "%",
        "&",
        "*",
        "+",
        ":",
        ";",
        "<",
        ">",
        "?",
        "@",
        "|",
        "~",
    ]
    _INVALID_PATH_CHARACTERS.extend(definitions.NON_PRINTABLE_CHARACTERS.keys())

    def __init__(self):
        """Initializes a data stream writer."""
        super().__init__()
        self._invalid_path_characters = str.maketrans(
            {value: "_" for value in self._INVALID_PATH_CHARACTERS}
        )
        self._normalized_target_paths = {}

    def GetDisplayPath(self, source_path_segments, source_data_stream_name):
        """Retrieves a path to display.

        Args:
          source_path_segments (list[str]): path segment of the source file.
          source_data_stream_name (str): name of the data stream of the source file.

        Returns:
          str: display path.
        """
        path_segments = [
            path_segment.translate(
                definitions.NON_PRINTABLE_CHARACTER_TRANSLATION_TABLE
            )
            for path_segment in source_path_segments
        ]

        display_path = "/".join(path_segments)
        if source_data_stream_name:
            display_path = ":".join([display_path, source_data_stream_name])

        return display_path

    def GetSanitizedPath(
        self, source_path_segments, source_data_stream_name, target_path
    ):
        """Retrieves a sanitized path.

        This function replaces non-printable and other invalid path characters with
        an underscore "_".

        It also replaces path traversal segments such as "." or ".." and ensures
        that the resulting destination path is within the target path.

        Args:
          source_path_segments (list[str]): path segment of the source file.
          source_data_stream_name (str): name of the data stream of the source file.
          target_path (str): path of the target directory.

        Returns:
          str: sanitized path.

        Raises:
          ValueError: if the destination path is not within the target path.
        """
        path_segments = []
        for path_segment in source_path_segments:
            path_segment = path_segment.translate(self._invalid_path_characters)
            if not path_segment:
                continue

            if path_segment in (".", ".."):
                path_segment = self._TRAVERSAL_SEGMENT_REPLACEMENT

            path_segments.append(path_segment)

        destination_path = os.path.join(target_path, *path_segments)
        if source_data_stream_name:
            source_data_stream_name = source_data_stream_name.translate(
                self._invalid_path_characters
            )
            destination_path = "_".join([destination_path, source_data_stream_name])

        if not self._IsPathContained(target_path, destination_path):
            raise ValueError(
                f"Destination path {destination_path:s} is not within "
                f"target path {target_path:s}"
            )

        return destination_path

    def _IsPathContained(self, target_path, destination_path):
        """Determines if a destination path is within a target path.

        Note that symbolic links are resolved, so that a symbolic link that
        points outside of the target path is considered to be outside.

        Args:
          target_path (str): path of the target directory.
          destination_path (str): path of the destination file.

        Returns:
          bool: True if the destination path is within the target path
              or False if not.
        """
        normalized_target_path = self._normalized_target_paths.get(target_path)
        if normalized_target_path is None:
            normalized_target_path = os.path.realpath(target_path)
            self._normalized_target_paths[target_path] = normalized_target_path

        normalized_destination_path = os.path.realpath(destination_path)

        if normalized_destination_path == normalized_target_path:
            return True

        target_directory_path = normalized_target_path + os.path.sep
        return normalized_destination_path.startswith(target_directory_path)

    def WriteDataStream(self, file_entry, data_stream_name, destination_path):
        """Writes the contents of the source data stream to a destination file.

        Note that this function will overwrite an existing file.

        Args:
          file_entry (dfvfs.FileEntry): file entry whose content is to be written.
          data_stream_name (str): name of the data stream whose content is to be
              written.
          destination_path (str): path of the destination file.
        """
        source_file_object = file_entry.GetFileObject(data_stream_name=data_stream_name)
        if source_file_object:
            with open(destination_path, "wb") as destination_file_object:
                source_file_object.seek(0, os.SEEK_SET)

                data = source_file_object.read(self._READ_BUFFER_SIZE)
                while data:
                    destination_file_object.write(data)
                    data = source_file_object.read(self._READ_BUFFER_SIZE)

    def CalculateHash(self, file_entry, data_stream_name):
        """Calculates the SHA-256 hash of the contents of a data stream.

        Args:
          file_entry (dfvfs.FileEntry): file entry containing the data stream.
          data_stream_name (str): name of the data stream.

        Returns:
          str: hexadecimal representation of the SHA-256 hash of the data stream.

        Raises:
          OSError: if the contents of the data stream cannot be read.
        """
        file_object = file_entry.GetFileObject(data_stream_name=data_stream_name)
        if not file_object:
            raise OSError("No data stream available.")

        hash_context = hashlib.sha256()

        file_object.seek(0, os.SEEK_SET)
        data = file_object.read(self._READ_BUFFER_SIZE)
        while data:
            hash_context.update(data)
            data = file_object.read(self._READ_BUFFER_SIZE)

        return hash_context.hexdigest()

    def CalculateHashAndReadData(self, file_entry, data_stream_name):
        """Calculates the SHA-256 hash of the contents of a data stream.

        This function opens the data stream only once and retains its contents
        if they fit in a single read buffer, so that the data stream can be
        written afterwards with WriteFileObject without reading it again.

        Args:
          file_entry (dfvfs.FileEntry): file entry containing the data stream.
          data_stream_name (str): name of the data stream.

        Returns:
          tuple[str, dfvfs.FileIO, bytes]: hexadecimal representation of the
              SHA-256 hash of the data stream, file-like object of the data stream
              and the contents of the data stream if they fit in a single read
              buffer or None otherwise.

        Raises:
          OSError: if the contents of the data stream cannot be read.
        """
        file_object = file_entry.GetFileObject(data_stream_name=data_stream_name)
        if not file_object:
            raise OSError("No data stream available.")

        hash_context = hashlib.sha256()

        file_object.seek(0, os.SEEK_SET)
        data = file_object.read(self._READ_BUFFER_SIZE)
        retained_data = data
        while data:
            hash_context.update(data)
            data = file_object.read(self._READ_BUFFER_SIZE)
            if data:
                retained_data = None

        return hash_context.hexdigest(), file_object, retained_data

    def WriteFileObject(self, file_object, destination_path, data=None):
        """Writes the contents of a file-like object to a destination file.

        Note that this function will overwrite an existing file.

        Args:
          file_object (dfvfs.FileIO): file-like object whose content is to be
              written.
          destination_path (str): path of the destination file.
          data (Optional[bytes]): contents of the file-like object, as retained by
              CalculateHashAndReadData, or None if the contents should be read from
              the file-like object.
        """
        with open(destination_path, "wb") as destination_file_object:
            if data is not None:
                destination_file_object.write(data)
            else:
                file_object.seek(0, os.SEEK_SET)

                data = file_object.read(self._READ_BUFFER_SIZE)
                while data:
                    destination_file_object.write(data)
                    data = file_object.read(self._READ_BUFFER_SIZE)
