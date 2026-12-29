#!/usr/bin/env python3
"""Tests for the dfVFS back-end helper functions."""

import unittest
import warnings

from dfvfs.lib import definitions as dfvfs_definitions

from dfimagetools import helpers
from dfimagetools import scripts
from dfimagetools.helpers import backend

from tests import test_lib


class SetDFVFSBackEndTest(test_lib.BaseTestCase):
    """Tests for the SetDFVFSBackEnd function."""

    _PREFERRED_BACK_END_NAMES = (
        "PREFERRED_APM_BACK_END",
        "PREFERRED_EXT_BACK_END",
        "PREFERRED_FAT_BACK_END",
        "PREFERRED_GPT_BACK_END",
        "PREFERRED_HFS_BACK_END",
        "PREFERRED_NTFS_BACK_END",
    )

    def setUp(self):
        """Saves the dfVFS preferred back-ends before each test."""
        self._preferred_back_ends = {
            name: getattr(dfvfs_definitions, name)
            for name in self._PREFERRED_BACK_END_NAMES
        }

    def tearDown(self):
        """Restores the dfVFS preferred back-ends after each test."""
        for name, value in self._preferred_back_ends.items():
            setattr(dfvfs_definitions, name, value)

    def testSetDFVFSBackEnd(self):
        """Tests the SetDFVFSBackEnd function."""
        backend.SetDFVFSBackEnd("TSK")
        self.assertEqual(
            dfvfs_definitions.PREFERRED_APM_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_TSK,
        )
        self.assertEqual(
            dfvfs_definitions.PREFERRED_EXT_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_TSK,
        )
        self.assertEqual(
            dfvfs_definitions.PREFERRED_FAT_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_TSK,
        )
        self.assertEqual(
            dfvfs_definitions.PREFERRED_GPT_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_TSK_PARTITION,
        )
        self.assertEqual(
            dfvfs_definitions.PREFERRED_HFS_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_TSK,
        )
        self.assertEqual(
            dfvfs_definitions.PREFERRED_NTFS_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_TSK,
        )

        backend.SetDFVFSBackEnd("APM")
        self.assertEqual(
            dfvfs_definitions.PREFERRED_APM_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_APM,
        )

        backend.SetDFVFSBackEnd("EXT")
        self.assertEqual(
            dfvfs_definitions.PREFERRED_EXT_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_EXT,
        )

        backend.SetDFVFSBackEnd("FAT")
        self.assertEqual(
            dfvfs_definitions.PREFERRED_FAT_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_FAT,
        )

        backend.SetDFVFSBackEnd("GPT")
        self.assertEqual(
            dfvfs_definitions.PREFERRED_GPT_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_GPT,
        )

        backend.SetDFVFSBackEnd("HFS")
        self.assertEqual(
            dfvfs_definitions.PREFERRED_HFS_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_HFS,
        )

        backend.SetDFVFSBackEnd("NTFS")
        self.assertEqual(
            dfvfs_definitions.PREFERRED_NTFS_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_NTFS,
        )

        # Unsupported or None value leaves preferred back-ends unchanged.
        backend.SetDFVFSBackEnd(None)
        self.assertEqual(
            dfvfs_definitions.PREFERRED_NTFS_BACK_END,
            dfvfs_definitions.TYPE_INDICATOR_NTFS,
        )

    def testSetDFVFSBackEndDeprecated(self):
        """Tests the deprecated SetDFVFSBackEnd functions."""
        for module in (helpers, scripts):
            backend.SetDFVFSBackEnd("EXT")

            with warnings.catch_warnings(record=True):
                module.SetDFVFSBackEnd("TSK")

            self.assertEqual(
                dfvfs_definitions.PREFERRED_EXT_BACK_END,
                dfvfs_definitions.TYPE_INDICATOR_TSK,
            )


if __name__ == "__main__":
    unittest.main()
