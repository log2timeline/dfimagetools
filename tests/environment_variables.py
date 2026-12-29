#!/usr/bin/env python3
"""Tests for the Windows environment variables collector."""

import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from dfimagetools import environment_variables

from tests import test_lib as shared_test_lib


class WindowsEnvironmentVariablesCollectorTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows environment variables collector."""

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_LOCAL_MACHINE\\System"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("Environment")
        registry_file.AddKeyByPath(
            "\\CurrentControlSet\\Control\\Session Manager", registry_key
        )

        value_data = "%SystemRoot%\\TEMP".encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "TEMP", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        registry_key.AddValue(registry_value)

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)

        software_prefix = "HKEY_LOCAL_MACHINE\\Software"
        software_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=software_prefix
        )

        profile_key = dfwinreg_fake.FakeWinRegistryKey("ProfileList")
        profile_key.AddValue(
            dfwinreg_fake.FakeWinRegistryValue(
                "ProgramData",
                data="C:\\ProgramData".encode("utf-16-le"),
                data_type=dfwinreg_definitions.REG_SZ,
            )
        )
        software_file.AddKeyByPath(
            "\\Microsoft\\Windows NT\\CurrentVersion", profile_key
        )

        win_nt_key = software_file.GetKeyByPath(
            "\\Microsoft\\Windows NT\\CurrentVersion"
        )
        win_nt_key.AddValue(
            dfwinreg_fake.FakeWinRegistryValue(
                "SystemRoot",
                data="C:\\Windows".encode("utf-16-le"),
                data_type=dfwinreg_definitions.REG_SZ,
            )
        )

        win_key = dfwinreg_fake.FakeWinRegistryKey("CurrentVersion")
        win_key.AddValue(
            dfwinreg_fake.FakeWinRegistryValue(
                "ProgramFilesDir",
                data="C:\\Program Files".encode("utf-16-le"),
                data_type=dfwinreg_definitions.REG_SZ,
            )
        )
        software_file.AddKeyByPath("\\Microsoft\\Windows", win_key)

        software_file.Open(None)
        registry.MapFile(software_prefix, software_file)
        return registry

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        collector_object = environment_variables.WindowsEnvironmentVariablesCollector()

        test_results = list(collector_object.Collect(registry))
        variables = {var.name: var.value for var in test_results}
        self.assertEqual(
            variables,
            {
                "%TEMP%": "%SystemRoot%\\TEMP",
                "%ProgramData%": "C:\\ProgramData",
                "%ProgramFiles%": "C:\\Program Files",
                "%SystemRoot%": "C:\\Windows",
            },
        )

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        collector_object = environment_variables.WindowsEnvironmentVariablesCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 0)


if __name__ == "__main__":
    unittest.main()
