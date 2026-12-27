# Using the tools

dfImageTools provides the following command-line tools for inspecting and
extracting data from storage media images:

* `extract_data_streams` — extracts file data streams matching one or more filters
* `list_file_entries` — lists file entry metadata in extended bodyfile format
* `map_extents` — maps file content and data stream byte extents
* `recursive_hasher` — calculates SHA-256 hashes for all files in a source
* `source_analyzer` — analyzes storage media layers, volumes, and file systems

For the full list of options supported by any tool, pass `-h` or `--help`.

Most tools accept common storage media image options such as `--back-end` (preferred
dfVFS back-end), `--credential TYPE:DATA` (to unlock encrypted volumes such as
BitLocker or LUKS), `--partitions`, `--sector-size`, `--snapshots`, and `--volumes`.

## extract_data_streams

Extracts file data streams from a storage media image into a target directory
(`-t` / `--target`, defaulting to `<image>.extracted` in the current directory).

At least one filter option is required:

* `--artifact-filters NAMES` — comma-separated forensic artifact definition names
  (optionally with `--artifact-definitions` or `--custom-artifact-definitions`)
* `--extension-filter EXTENSIONS` — comma-separated file extensions (e.g. `csv,docx,pst`)
* `--name-filter NAMES` — comma-separated file names (e.g. `NTUSER.DAT,UsrClass.dat`)
* `--path PATH` — path of a specific data stream to extract
* `--time-filter TIME_START_END` — repeatable time range filter formatted as
  `TIME_VALUE,START_DATE_TIME,END_DATE_TIME`

By default, `extract_data_streams` calculates a SHA-256 hash per data stream,
skips duplicates, and writes a `hashes.json` file to the target directory. Use
`--include-duplicates` to keep duplicate files and `--no-hashes` to omit
`hashes.json`.

Example:

```bash
$ extract_data_streams --extension-filter txt --target output image.qcow2
[INFO] File entry filters:
[INFO] 	extensions: txt
[INFO] Extracting: /passwords.txt to: output/passwords.txt
[INFO] Writing hashes.json to: output
```

## list_file_entries

Lists metadata of file entries in a storage media image in the
[extended bodyfile 3 format](../Bodyfile-format.md).

Common options:

* `--artifact-filters NAMES` — restrict output to matching forensic artifact definitions
* `--no-aliases` — use volume/partition indices (e.g. `/apfs1`) instead of aliases
* `--use-original-md5` — use the original bodyfile MD5 placeholder format instead of
  human-readable placeholders such as `N/A (skipped)`

Example:

```bash
$ list_file_entries image.qcow2
# extended bodyfile 3 format
N/A (skipped)|/|2|drwxr-xr-x|151107|5000|0|1337961655|1337961653|1337961653|
N/A (skipped)|/lost+found|11|drwx------|0|0|0|1337961350|1337961350|1337961350|
N/A (skipped)|/a_directory|12|drwxr-xr-x|151107|5000|0|1337961564|1337961563|1337961563|
N/A (skipped)|/a_directory/another_file|16|-rw-------|151107|5000|22|1337961563|1337961563|1337961563|
N/A (skipped)|/a_directory/a_file|14|-rw-------|151107|5000|53|1337961554|1337961554|1337961554|
N/A (skipped)|/passwords.txt|15|-r--------|151107|5000|116|1337961653|1337961653|1337961663|
```

## map_extents

Maps non-sparse byte extents (`Start offset`, `End offset`, `Extent type`, and
`Path hint`) for file contents and named data streams in a storage media image.

Example:

```bash
$ map_extents image.qcow2
Start offset	End offset	Extent type	Path hint
0x00007c00	0x00008000	FILE_CONTENT	/a_directory/another_file
0x00007800	0x00007c00	FILE_CONTENT	/a_directory/a_file
0x00005800	0x00005c00	FILE_CONTENT	/passwords.txt
```

## recursive_hasher

Calculates a SHA-256 message digest hash for every file in a directory or
storage media image.

Common options:

* `--extended-attributes` — include extended attributes
* `--no-aliases` — use volume/partition indices instead of aliases
* `--stop-on-error` — stop processing on the first read or hashing error

Example:

```bash
$ recursive_hasher image.qcow2
c7fbc0e821c0871805a99584c6a384533909f68a6bbe9a2a687d28d9f3b10c16	/a_directory/another_file
4a49638d0e1055fd9e4c17fef7fdf4d6ccf892b6d9c2f64164203c4bfb0ec92d	/a_directory/a_file
02a2a6af2f1ecf4720d7d49d640f0d0a269a7ec733e41973bdd34f09dad0e252	/passwords.txt
```

## source_analyzer

Analyzes storage media image layers, volume systems, encrypted volumes, and file
systems using dfVFS. This is particularly useful for troubleshooting issues when
opening a storage media image with dfVFS-based tools such as Plaso.

Options:

* `--back-end BACK_END` — preferred dfVFS back-end (for example `NTFS`, `EXT`, `FAT`,
  `GPT`, `HFS`, `APM`, or `TSK`)
* `--no-auto-recurse` — stop after each scan step instead of automatically recursing
  into nested layers, which helps pinpoint which storage media, volume system, or
  file system layer causes an error
* `--sector-size SIZE` — number of bytes per sector

Example:

```bash
$ source_analyzer image.qcow2
Source type		: storage media image

OS: location: /path/to/image.qcow2
  QCOW: 
    EXT: location: /

Completed.
```

Running with `--no-auto-recurse` shows each scan step individually:

```bash
$ source_analyzer --no-auto-recurse image.qcow2
Scan step: 0
Source type		: storage media image

OS: location: /path/to/image.qcow2
  QCOW: 

Scan step: 1
Source type		: storage media image

OS: location: /path/to/image.qcow2
  QCOW: 
    EXT: location: /

Completed.
```
