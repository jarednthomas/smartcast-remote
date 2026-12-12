import json
import re
from typing import Any

import requests


APP_CATALOG_URL = "https://scfs.vizio.com/appservice/vizio_apps_prod.json"
APP_AVAILABILITY_URL = (
    "https://scfs.vizio.com/appservice/app_availability_prod.json"
)


def _find_value(data: Any, key: str) -> Any:
    if isinstance(data, dict):
        for name, value in data.items():
            if name.lower() == key.lower():
                return value
        for value in data.values():
            found = _find_value(value, key)
            if found is not None:
                return found
    elif isinstance(data, list):
        for value in data:
            found = _find_value(value, key)
            if found is not None:
                return found
    return None


def _device_profile(device_info: Any, availability: list[Any]) -> tuple[str, str]:
    binaries = _find_value(device_info, "BINARIES")
    vizios = _find_value(binaries, "ViziOS") if binaries is not None else None
    match = re.match(r"^(mtk|ntv?)(\d+)", str(vizios or ""), re.IGNORECASE)
    chipset = ""
    if match:
        family = "MT" if match.group(1).lower() == "mtk" else "NT"
        chipset = family + match.group(2)
        keys = set()
        for entry in availability:
            if isinstance(entry, dict) and isinstance(entry.get("chipsets"), dict):
                keys.update(entry["chipsets"])
        if chipset == "MT5586" and chipset not in keys and "MT5586L" in keys:
            chipset = "MT5586L"

    system_info = _find_value(device_info, "SYSTEM_INFO")
    firmware = _find_value(system_info, "VERSION") if system_info is not None else ""
    return chipset, str(firmware or "")


def _version_parts(value: Any) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", str(value)))


def _compare_versions(left: tuple[int, ...], right: tuple[int, ...]) -> int:
    length = max(len(left), len(right))
    left = left + (0,) * (length - len(left))
    right = right + (0,) * (length - len(right))
    return (left > right) - (left < right)


def _matches_firmware(payload: dict[str, Any], firmware: str) -> bool:
    if not firmware:
        return True
    version = _version_parts(firmware)
    minimum = payload.get("firmwareMinimum")
    maximum = payload.get("firmwareMaximum")
    if minimum and _compare_versions(version, _version_parts(minimum)) < 0:
        return False
    if maximum and _compare_versions(version, _version_parts(maximum)) > 0:
        return False
    return True


def _launch_config(
    app_id: str, availability: list[Any], chipset: str, firmware: str
) -> dict[str, Any] | None:
    for entry in availability:
        if not isinstance(entry, dict) or str(entry.get("id", "")) != app_id:
            continue
        chipsets = entry.get("chipsets")
        if not isinstance(chipsets, dict):
            return None
        chipset_keys = [chipset, "*"] if chipset else ["*"]
        for key in chipset_keys:
            payloads = chipsets.get(key)
            if not isinstance(payloads, list):
                continue
            for item in payloads:
                if not isinstance(item, dict) or not _matches_firmware(item, firmware):
                    continue
                encoded = item.get("app_type_payload")
                if not isinstance(encoded, str):
                    continue
                try:
                    config = json.loads(encoded)
                except json.JSONDecodeError:
                    continue
                if (
                    isinstance(config, dict)
                    and config.get("APP_ID") is not None
                    and config.get("NAME_SPACE") is not None
                ):
                    return {
                        "APP_ID": str(config["APP_ID"]),
                        "NAME_SPACE": int(config["NAME_SPACE"]),
                        "MESSAGE": str(config.get("MESSAGE") or "None"),
                    }
        return None
    return None


def supported_apps_from_data(
    catalog: Any, availability_data: Any, device_info: Any
) -> list[dict[str, Any]]:
    if not isinstance(catalog, list) or not isinstance(availability_data, list):
        raise ValueError("Vizio app catalog response has an invalid format")

    chipset, firmware = _device_profile(device_info, availability_data)
    apps = []
    seen = set()

    for record in catalog:
        if not isinstance(record, dict) or not isinstance(record.get("name"), str):
            continue
        raw_id = record.get("id")
        if isinstance(raw_id, list):
            raw_id = raw_id[0] if raw_id else None
        if raw_id is None:
            continue
        app_id = str(raw_id)
        if app_id in seen:
            continue

        config = _launch_config(app_id, availability_data, chipset, firmware)
        if config is None:
            legacy = record.get("config")
            if isinstance(legacy, dict):
                legacy = [legacy]
            if isinstance(legacy, list):
                for item in legacy:
                    if (
                        isinstance(item, dict)
                        and item.get("APP_ID") is not None
                        and item.get("NAME_SPACE") is not None
                    ):
                        config = {
                            "APP_ID": str(item["APP_ID"]),
                            "NAME_SPACE": int(item["NAME_SPACE"]),
                            "MESSAGE": str(item.get("MESSAGE") or "None"),
                        }
                        break
        if config is None:
            continue

        seen.add(app_id)
        apps.append({"id": app_id, "name": record["name"], "config": config})

    return apps


def fetch_supported_apps(
    session: requests.Session, tv_ip: str, headers: dict[str, str]
) -> list[dict[str, Any]]:
    catalog_response = requests.get(APP_CATALOG_URL, timeout=8)
    catalog_response.raise_for_status()
    availability_response = requests.get(APP_AVAILABILITY_URL, timeout=8)
    availability_response.raise_for_status()
    device_response = session.get(
        f"https://{tv_ip}:7345/state/device/deviceinfo",
        headers=headers,
        timeout=8,
    )
    device_response.raise_for_status()
    return supported_apps_from_data(
        catalog_response.json(),
        availability_response.json(),
        device_response.json(),
    )
