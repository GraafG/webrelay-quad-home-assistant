#!/usr/bin/env python3
"""Generate namespaced WebRelay Home Assistant examples without changing the source."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
VALID_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
VALID_TRANSPORTS = {"modbus", "xml", "http"}
SAMPLE_IP = "192.0.2.10"
MERGED_KEYS = ("modbus", "rest", "rest_command", "input_number", "script")
DASHBOARD_FILES = {
    "modbus": "webrelay-quad-view.yaml",
    "xml": "webrelay-xml-view.yaml",
    "http": "webrelay-http-view.yaml",
}


def load_devices(config_path: Path) -> list[dict[str, Any]]:
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read device configuration {config_path}: {exc}") from exc

    if not isinstance(config, dict) or not isinstance(config.get("devices"), list):
        raise ValueError("Configuration must contain a 'devices' list.")
    if not config["devices"]:
        raise ValueError("Configuration must contain at least one device.")

    devices: list[dict[str, Any]] = []
    names: set[str] = set()
    namespaces: dict[str, str] = {}
    hosts: dict[str, str] = {}
    for index, raw in enumerate(config["devices"], start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Device {index} must be an object.")

        name = raw.get("name")
        namespace = raw.get("namespace", name)
        host = raw.get("host")
        transports = raw.get("transports", sorted(VALID_TRANSPORTS))
        if not isinstance(name, str) or not VALID_NAME.fullmatch(name):
            raise ValueError(
                f"Device {index} name must match ^[a-z][a-z0-9_]*$."
            )
        if name in names:
            raise ValueError(f"Device name '{name}' is duplicated.")
        names.add(name)
        if namespace != "" and (
            not isinstance(namespace, str) or not VALID_NAME.fullmatch(namespace)
        ):
            raise ValueError(
                f"Device '{name}' namespace must be empty or match "
                "^[a-z][a-z0-9_]*$."
            )
        if namespace in namespaces:
            raise ValueError(
                f"Device '{name}' uses effective namespace {namespace!r}, which is "
                f"already used by device '{namespaces[namespace]}'."
            )
        namespaces[namespace] = name

        if not isinstance(host, str):
            raise ValueError(f"Device '{name}' must have a string host.")
        try:
            address = ipaddress.ip_address(host)
        except ValueError as exc:
            raise ValueError(f"Device '{name}' host must be an IPv4 address.") from exc
        if address.version != 4:
            raise ValueError(f"Device '{name}' host must be IPv4.")
        if address.is_loopback or address.is_link_local or address.is_multicast or address.is_unspecified:
            raise ValueError(f"Device '{name}' host is not a usable device address.")
        canonical_host = str(address)
        if canonical_host in hosts:
            raise ValueError(
                f"Device '{name}' host {canonical_host} is already used by "
                f"device '{hosts[canonical_host]}'."
            )
        hosts[canonical_host] = name

        if not isinstance(transports, list) or not all(
            isinstance(item, str) for item in transports
        ):
            raise ValueError(f"Device '{name}' transports must be a list.")
        if len(set(transports)) != len(transports):
            raise ValueError(f"Device '{name}' transports contain duplicates.")
        unknown = set(transports) - VALID_TRANSPORTS
        if unknown:
            raise ValueError(
                f"Device '{name}' has unknown transports: {', '.join(sorted(unknown))}."
            )
        if not transports:
            raise ValueError(f"Device '{name}' must select at least one transport.")

        devices.append(
            {
                "name": name,
                "namespace": namespace,
                "host": host,
                "transports": list(transports),
            }
        )
    return devices


def render_source(text: str, host: str, namespace: str) -> str:
    rendered = text.replace(SAMPLE_IP, host)
    if namespace:
        label = namespace.replace("_", " ").title()
        rendered = rendered.replace("WebRelay", f"{label} WebRelay")
        rendered = rendered.replace("webrelay", f"{namespace}_webrelay")
    return rendered


def split_top_level_yaml(text: str) -> dict[str, list[str]]:
    blocks: dict[str, list[str]] = {}
    current_key: str | None = None
    for line in text.splitlines():
        match = re.match(r"^([a-zA-Z_][a-zA-Z0-9_]*):\s*$", line)
        if match:
            current_key = match.group(1)
            blocks[current_key] = [line]
        elif current_key is not None:
            blocks[current_key].append(line)
    return blocks


def build_combined_package(
    host: str,
    namespace: str,
    source_root: Path = REPOSITORY_ROOT,
    transports: set[str] | None = None,
) -> str:
    selected = set(transports or VALID_TRANSPORTS)
    sources = [source_root / "shared" / "pulse_helpers.yaml"]
    if "modbus" in selected:
        sources.append(source_root / "modbus" / "webrelay_quad.yaml")
    if "xml" in selected:
        sources.append(source_root / "xml" / "webrelay_quad.yaml")
    if {"xml", "http"} & selected:
        sources.append(source_root / "shared" / "http_commands.yaml")
    blocks = [
        split_top_level_yaml(
            render_source(path.read_text(encoding="utf-8"), host, namespace)
        )
        for path in sources
    ]

    output = [
        "# Complete single-file package for the selected WebRelay transport tabs.",
        f"# Device address: {host}. Review safety guidance before connecting loads.",
        "# Load only this merged package for the selected transports; do not also load",
        "# the split component packages used as readable examples in the repository.",
    ]
    for key in MERGED_KEYS:
        fragments = [source[key][1:] for source in blocks if key in source]
        if not fragments:
            continue
        output.append("")
        output.append(f"{key}:")
        for fragment in fragments:
            output.extend(fragment)
    return "\n".join(output).rstrip() + "\n"


def generate(
    devices: list[dict[str, Any]], output_root: Path, source_root: Path = REPOSITORY_ROOT
) -> list[Path]:
    destinations = [output_root / device["name"] for device in devices]
    existing = [path for path in destinations if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing output: "
            + ", ".join(str(path) for path in existing)
        )

    written: list[Path] = []
    output_root.mkdir(parents=True, exist_ok=True)
    for device, destination in zip(devices, destinations):
        name = device["name"]
        namespace = device["namespace"]
        host = device["host"]
        transports = device["transports"]
        destination.mkdir(parents=True)

        for transport in transports:
            source = source_root / transport / "dashboard-view.yaml"
            target = destination / DASHBOARD_FILES[transport]
            target.write_text(
                render_source(source.read_text(encoding="utf-8"), host, namespace),
                encoding="utf-8",
            )
            written.append(target)

        target = destination / "webrelay_quad.yaml"
        target.write_text(
            build_combined_package(
                host, namespace, source_root, set(transports)
            ),
            encoding="utf-8",
        )
        written.append(target)

    return written


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate namespaced WebRelay Home Assistant package examples."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("devices.local.json"),
        help="Private JSON device list (copy devices.example.json to start).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("generated"),
        help="New output directory; existing device directories are never overwritten.",
    )
    args = parser.parse_args()

    try:
        devices = load_devices(args.config)
        written = generate(devices, args.output)
    except (OSError, ValueError, FileExistsError) as exc:
        parser.error(str(exc))

    print(f"Generated {len(written)} files for {len(devices)} device(s) in {args.output}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
