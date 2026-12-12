import unittest

from app_catalog import supported_apps_from_data


class SupportedAppsTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [
            {"id": "10", "name": "Supported app"},
            {"id": "11", "name": "Wrong chipset"},
            {"id": "12", "name": "Wrong firmware"},
        ]
        self.availability = [
            {
                "id": "10",
                "chipsets": {
                    "MT5583": [
                        {
                            "app_type_payload": (
                                '{"APP_ID":"app-10","NAME_SPACE":5,"MESSAGE":"None"}'
                            ),
                            "firmwareMinimum": "3.0.0",
                            "firmwareMaximum": "4.0.0",
                        }
                    ]
                },
            },
            {
                "id": "11",
                "chipsets": {
                    "NT72690": [
                        {
                            "app_type_payload": (
                                '{"APP_ID":"app-11","NAME_SPACE":5}'
                            ),
                        }
                    ]
                },
            },
            {
                "id": "12",
                "chipsets": {
                    "MT5583": [
                        {
                            "app_type_payload": (
                                '{"APP_ID":"app-12","NAME_SPACE":5}'
                            ),
                            "firmwareMinimum": "4.0.0",
                        }
                    ]
                },
            },
        ]
        self.device_info = {
            "ITEMS": [
                {
                    "VALUE": {
                        "BINARIES": {"ViziOS": "mtk5583-1.6.1"},
                        "SYSTEM_INFO": {"VERSION": "3.5.0"},
                    }
                }
            ]
        }

    def test_includes_only_compatible_launchable_apps(self):
        apps = supported_apps_from_data(
            self.catalog, self.availability, self.device_info
        )

        self.assertEqual(
            apps,
            [
                {
                    "id": "10",
                    "name": "Supported app",
                    "config": {
                        "APP_ID": "app-10",
                        "NAME_SPACE": 5,
                        "MESSAGE": "None",
                    },
                }
            ],
        )

    def test_rejects_malformed_catalog(self):
        with self.assertRaises(ValueError):
            supported_apps_from_data({}, self.availability, self.device_info)

    def test_uses_wildcard_launch_data_when_device_profile_is_unknown(self):
        catalog = [{"id": "20", "name": "Wildcard app"}]
        availability = [
            {
                "id": "20",
                "chipsets": {
                    "*": [
                        {
                            "app_type_payload": (
                                '{"APP_ID":"app-20","NAME_SPACE":4}'
                            ),
                            "firmwareMinimum": "3.0.0.0",
                        }
                    ]
                },
            }
        ]

        apps = supported_apps_from_data(catalog, availability, {})

        self.assertEqual(apps[0]["config"]["APP_ID"], "app-20")


if __name__ == "__main__":
    unittest.main()
