from __future__ import annotations

import itertools
import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from yaml.constructor import ConstructorError


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.generate_packages import (  # noqa: E402
    DASHBOARD_FILES,
    VALID_TRANSPORTS,
    build_combined_package,
    generate,
    load_devices,
)


class UniqueKeyLoader(yaml.SafeLoader):
    pass


def construct_unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"duplicate key: {key}",
                key_node.start_mark,
            )
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_unique_mapping
)


def load_yaml(path: Path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)


def walk(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item)
    elif isinstance(value, str):
        yield value


def slug(value: str) -> str:
    return re.sub(
        r"_+",
        "_",
        re.sub(r"[^a-z0-9]+", "_", value.lower()),
    ).strip("_")


def collect_unique_ids(value) -> list[str]:
    found = []
    if isinstance(value, dict):
        if "unique_id" in value:
            found.append(value["unique_id"])
        for item in value.values():
            found.extend(collect_unique_ids(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(collect_unique_ids(item))
    return found


def assert_package_references(test, package, dashboards):
    entities = {
        f"input_number.{key}" for key in package.get("input_number", {})
    }
    for hub in package.get("modbus", []):
        entities.update(
            f"switch.{slug(item['name'])}" for item in hub.get("switches", [])
        )
    for block in package.get("rest", []):
        entities.update(
            f"binary_sensor.{slug(item['name'])}"
            for item in block.get("binary_sensor", [])
        )
    known_actions = {f"script.{key}" for key in package.get("script", {})}
    for dashboard in dashboards:
        test.assertNotIn("{{", "\n".join(walk(dashboard)))
        references = {
            match
            for value in walk(dashboard)
            for match in re.findall(
                r"(?:switch|binary_sensor|input_number)\.[a-z0-9_]+",
                value,
            )
        }
        test.assertLessEqual(references, entities)
        actions = {
            value
            for value in walk(dashboard)
            if re.match(r"^script\.", value)
        }
        test.assertLessEqual(actions, known_actions)
        test.assertFalse(
            any(
                match != "button.press"
                for value in walk(dashboard)
                for match in re.findall(r"button\.[a-z0-9_]+", value)
            ),
            "dashboard buttons must be actions, not generated template entities",
        )


class RepositoryTests(unittest.TestCase):
    def test_yaml_files_parse_without_duplicate_keys(self):
        files = sorted(ROOT.glob("**/*.yaml"))
        self.assertGreaterEqual(len(files), 12)
        for path in files:
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertIsInstance(load_yaml(path), dict)

    def test_shared_helpers_and_http_scripts_are_singletons(self):
        helpers = load_yaml(ROOT / "shared" / "pulse_helpers.yaml")
        self.assertEqual(set(helpers), {"input_number"})
        self.assertEqual(len(helpers["input_number"]), 4)
        self.assertTrue(
            all(
                helper["initial"] == 1.5
                for helper in helpers["input_number"].values()
            )
        )

        shared = load_yaml(ROOT / "shared" / "http_commands.yaml")
        self.assertEqual(set(shared), {"rest_command", "script"})
        self.assertEqual(set(shared["rest_command"]), {"webrelay_http_get"})
        self.assertEqual(
            set(shared["script"]),
            {
                "webrelay_http_set_relay",
                "webrelay_http_pulse_relay",
                "webrelay_http_pulse_preset",
                "webrelay_http_all_off",
            },
        )

        combined = "relay1State=0&relay2State=0&relay3State=0&relay4State=0"
        all_off = shared["script"]["webrelay_http_all_off"]["sequence"]
        self.assertEqual(len(all_off), 2)
        self.assertEqual(all_off[0]["data"]["query"], combined)
        self.assertEqual(
            all_off[0]["response_variable"], "webrelay_http_response"
        )
        self.assertIs(all_off[0]["continue_on_error"], False)
        self.assertIn("status", all_off[1]["if"][0]["value_template"])

        for script in shared["script"].values():
            actions = [
                (index, step)
                for index, step in enumerate(script["sequence"])
                if step.get("action") == "rest_command.webrelay_http_get"
            ]
            self.assertEqual(len(actions), 1)
            index, action = actions[0]
            self.assertEqual(action["response_variable"], "webrelay_http_response")
            self.assertIs(action["continue_on_error"], False)
            self.assertIn("status", script["sequence"][index + 1]["if"][0]["value_template"])

    def test_transport_components_do_not_duplicate_shared_keys(self):
        for transport in ("modbus", "xml", "http"):
            component = load_yaml(ROOT / transport / "webrelay_quad.yaml")
            self.assertNotIn("input_number", component)
            self.assertNotIn("template", component)
        self.assertEqual(load_yaml(ROOT / "http" / "webrelay_quad.yaml"), {})
        modbus = load_yaml(ROOT / "modbus" / "webrelay_quad.yaml")
        self.assertNotIn("rest_command", modbus)
        self.assertNotIn("rest", modbus)
        xml = load_yaml(ROOT / "xml" / "webrelay_quad.yaml")
        self.assertNotIn("rest_command", xml)
        self.assertNotIn("script", xml)

    def test_xml_state_templates_use_live_verified_from_json_shape(self):
        rest_value = json.dumps(
            {
                "datavalues": {
                    "relay1state": "1",
                    "relay2state": "0",
                    "relay3state": "1",
                    "relay4state": "0",
                }
            }
        )
        parsed = json.loads(rest_value)["datavalues"]
        sensors = load_yaml(ROOT / "xml" / "webrelay_quad.yaml")["rest"][0][
            "binary_sensor"
        ]
        self.assertEqual(len(sensors), 4)
        for relay, sensor in enumerate(sensors, start=1):
            template = sensor["value_template"]
            self.assertIn("value | from_json", template)
            self.assertIn(f".datavalues.relay{relay}state", template)
            self.assertEqual(
                parsed[f"relay{relay}state"],
                "1" if relay in (1, 3) else "0",
            )

    def test_all_transport_combinations_are_complete_and_reference_safe(self):
        combinations = []
        for size in range(1, len(VALID_TRANSPORTS) + 1):
            combinations.extend(
                itertools.combinations(sorted(VALID_TRANSPORTS), size)
            )
        self.assertEqual(len(combinations), 7)

        with tempfile.TemporaryDirectory() as temp_dir:
            for index, selected in enumerate(combinations, start=1):
                name = "_".join(selected)
                device = {
                    "name": name,
                    "namespace": name,
                    "host": f"192.0.2.{index}",
                    "transports": list(selected),
                }
                output = Path(temp_dir) / name
                written = generate([device], output, ROOT)
                destination = output / name
                package_path = destination / "webrelay_quad.yaml"
                package = load_yaml(package_path)
                expected_keys = {"input_number"}
                if "modbus" in selected:
                    expected_keys.update({"modbus", "script"})
                if "xml" in selected:
                    expected_keys.add("rest")
                if {"xml", "http"} & set(selected):
                    expected_keys.update({"rest_command", "script"})
                self.assertEqual(set(package), expected_keys, selected)
                self.assertEqual(len(package["input_number"]), 4)
                self.assertNotIn("template", package)

                scripts = package.get("script", {})
                expected_scripts = 4 if {"xml", "http"} & set(selected) else 0
                if "modbus" in selected:
                    expected_scripts += 3
                self.assertEqual(len(scripts), expected_scripts, selected)
                self.assertEqual(
                    bool(package.get("rest_command")),
                    bool({"xml", "http"} & set(selected)),
                )
                unique_ids = collect_unique_ids(package)
                self.assertEqual(len(unique_ids), len(set(unique_ids)), selected)

                dashboards = [
                    load_yaml(destination / DASHBOARD_FILES[transport])
                    for transport in selected
                ]
                self.assertEqual(len(written), len(selected) + 1)
                assert_package_references(self, package, dashboards)

    def test_generator_supports_five_devices_with_unique_ip_and_namespace(self):
        devices = [
            {
                "name": f"device_{index}",
                "namespace": f"site_{index}",
                "host": f"192.0.2.{index + 20}",
                "transports": ["modbus", "xml", "http"],
            }
            for index in range(1, 6)
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "devices.json"
            config_path.write_text(json.dumps({"devices": devices}), encoding="utf-8")
            loaded = load_devices(config_path)
            output = Path(temp_dir) / "output"
            written = generate(loaded, output, ROOT)
            self.assertEqual(len(written), 20)
            hosts = []
            namespaces = []
            for index in range(1, 6):
                package = load_yaml(
                    output / f"device_{index}" / "webrelay_quad.yaml"
                )
                hosts.append(package["modbus"][0]["host"])
                namespaces.append(package["modbus"][0]["name"])
            self.assertEqual(len(set(hosts)), 5)
            self.assertEqual(len(set(namespaces)), 5)

    def test_generator_rejects_duplicate_ips_and_effective_namespaces(self):
        cases = (
            (
                [
                    {"name": "one", "host": "192.0.2.31"},
                    {"name": "two", "host": "192.0.2.31"},
                ],
                "host 192.0.2.31 is already used",
            ),
            (
                [
                    {
                        "name": "one",
                        "namespace": "shared",
                        "host": "192.0.2.32",
                    },
                    {
                        "name": "two",
                        "namespace": "shared",
                        "host": "192.0.2.33",
                    },
                ],
                "effective namespace 'shared'",
            ),
        )
        for devices, expected in cases:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temp_dir:
                config_path = Path(temp_dir) / "devices.json"
                config_path.write_text(
                    json.dumps({"devices": devices}), encoding="utf-8"
                )
                with self.assertRaisesRegex(ValueError, expected):
                    load_devices(config_path)

    def test_generator_preserves_default_ids_and_paths(self):
        devices = load_devices(ROOT / "rendered.default.json")
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "rendered"
            written = generate(devices, output, ROOT)
            default = output / "default"
            package = load_yaml(default / "webrelay_quad.yaml")
            self.assertEqual(package["modbus"][0]["name"], "webrelay_quad")
            self.assertEqual(
                package["modbus"][0]["switches"][0]["unique_id"],
                "webrelay_quad_relay_1",
            )
            self.assertEqual(len(package["input_number"]), 4)
            self.assertNotIn("template", package)
            self.assertEqual(
                load_yaml(default / "webrelay-quad-view.yaml")["path"],
                "webrelay-quad",
            )
            self.assertEqual(len(written), 4)

    def test_committed_render_matches_generator_output(self):
        expected = build_combined_package("192.0.2.10", "", ROOT)
        self.assertEqual(
            expected,
            (ROOT / "rendered" / "default" / "webrelay_quad.yaml").read_text(
                encoding="utf-8"
            ),
        )
        for transport, filename in DASHBOARD_FILES.items():
            self.assertEqual(
                (ROOT / transport / "dashboard-view.yaml").read_text(
                    encoding="utf-8"
                ),
                (ROOT / "rendered" / "default" / filename).read_text(
                    encoding="utf-8"
                ),
            )

    def test_generator_refuses_overwrite_and_unsafe_config(self):
        devices = load_devices(ROOT / "rendered.default.json")
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "generated"
            generate(devices, output, ROOT)
            with self.assertRaises(FileExistsError):
                generate(devices, output, ROOT)

            config_path = Path(temp_dir) / "bad.json"
            config_path.write_text(
                json.dumps({"devices": [{"name": "../bad", "host": "127.0.0.1"}]}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_devices(config_path)

    def test_documentation_screenshots_are_1920x1080_pngs(self):
        images = ROOT / "docs" / "images"
        references = []
        for source in (ROOT / "README.md", ROOT / "docs" / "dashboard.md"):
            for target in re.findall(
                r"\[[^\]]*\]\(([^)]+)\)",
                source.read_text(encoding="utf-8"),
            ):
                parsed = urlsplit(target)
                if parsed.scheme or parsed.netloc:
                    continue
                path = (source.parent / parsed.path).resolve()
                if images in path.parents:
                    references.append((source, path))

        self.assertTrue(references, "no documentation screenshots referenced")
        for source, path in references:
            with self.subTest(source=source.relative_to(ROOT), image=path.name):
                self.assertTrue(path.is_file(), f"missing screenshot: {path}")
                with path.open("rb") as image:
                    header = image.read(24)
                self.assertEqual(len(header), 24)
                self.assertEqual(
                    header[:16], b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                )
                self.assertEqual(struct.unpack(">II", header[16:24]), (1920, 1080))

    def test_documentation_caveats_and_local_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        guide = (ROOT / "docs" / "dashboard.md").read_text(encoding="utf-8")
        combined = readme + "\n" + guide
        self.assertNotIn("unexpected ON", combined)
        for phrase in (
            "every 10 seconds",
            "command-only",
            "controlled POST actuation was not tested",
            "have not been loaded into Home Assistant",
            "GET-only",
            "2026-12-19T21:12:36Z",
            "0/1/0/0",
            "shared/pulse_helpers.yaml",
            "direct dashboard actions",
        ):
            self.assertIn(phrase, combined)

        for source in (
            ROOT / "README.md",
            ROOT / "docs" / "dashboard.md",
            ROOT / "rendered" / "default" / "README.md",
        ):
            for target in re.findall(
                r"\[[^\]]*\]\(([^)]+)\)",
                source.read_text(encoding="utf-8"),
            ):
                parsed = urlsplit(target)
                if parsed.scheme or parsed.netloc:
                    continue
                resolved = (source.parent / parsed.path).resolve()
                self.assertTrue(resolved.exists(), f"{source}: missing {target}")
                if parsed.fragment and resolved.suffix == ".md":
                    headings = {
                        re.sub(
                            r"\s+",
                            "-",
                            re.sub(
                                r"[^\w\- ]",
                                "",
                                match.group(1).strip().lower(),
                            ),
                        )
                        for match in re.finditer(
                            r"^#{1,6}\s+(.+?)\s*$",
                            resolved.read_text(encoding="utf-8"),
                            re.MULTILINE,
                        )
                    }
                    self.assertIn(
                        parsed.fragment,
                        headings,
                        f"{source}: missing anchor {target}",
                    )


if __name__ == "__main__":
    unittest.main()
