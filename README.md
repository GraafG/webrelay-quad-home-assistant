# WebRelay-Quad and Home Assistant

Control an original ControlByWeb WebRelay-Quad locally with Home Assistant. Choose the transport that fits the job: [**Modbus**](modbus/) combines controls and state, [**XML**](xml/) polls `stateFull.xml` and uses its XML-returning commands, and [**HTTP**](http/) provides plain command controls without state polling.

**Dashboard guide:** [WebRelay dashboard tabs and 2026-12-19 verification](docs/dashboard.md) explains the three dashboard views, their state sources, controls, confirmations, and the observed device tests.

See the [1920x1080 dashboard screenshots](docs/dashboard.md#screenshots) for top and bottom views of all three tabs; these show layout only, not validation of the final merged package or its button actions.

This is an independent community example, not a ControlByWeb product. The repository keeps separate transport dashboards and state components, while generated deployments merge shared helpers and shared HTTP commands into one package per device/namespace. This avoids duplicate YAML keys when Modbus, XML, and HTTP are selected together.

## Transport navigation

| Transport | State in Home Assistant | Controls | Files |
| --- | --- | --- | --- |
| [Modbus](modbus/) | Four coil-backed switches | Latched ON/OFF, timed pulse, set-all, all-off | Source component [`webrelay_quad.yaml`](modbus/webrelay_quad.yaml), source view [`dashboard-view.yaml`](modbus/dashboard-view.yaml) |
| [XML](xml/) | Four binary sensors from `stateFull.xml` | ON/OFF, custom pulse, device-preset pulse, all-off | Source component [`webrelay_quad.yaml`](xml/webrelay_quad.yaml), source view [`dashboard-view.yaml`](xml/dashboard-view.yaml) |
| [HTTP](http/) | None; command-only | ON/OFF, custom pulse, device-preset pulse, all-off | Source marker [`webrelay_quad.yaml`](http/webrelay_quad.yaml), source view [`dashboard-view.yaml`](http/dashboard-view.yaml) |

All generated selections also include [`shared/pulse_helpers.yaml`](shared/pulse_helpers.yaml): one `webrelay_pulse_1` through `webrelay_pulse_4` helper set. XML and HTTP selections additionally include [`shared/http_commands.yaml`](shared/http_commands.yaml): one GET service and one common command-script API. The dashboard cards call those scripts directly, so no template-button wrapper entities are generated. The deployable output is the generated merged `webrelay_quad.yaml`, not the split files shown in this table.

The transport packages map to the dashboard tabs named **WebRelay · Modbus**, **WebRelay · XML**, and **WebRelay · HTTP**. The default Modbus tab keeps the existing `webrelay-quad` path so current bookmarks continue to work. Generated namespaced variants change the path with the namespace. See the [dashboard guide](docs/dashboard.md#package-to-tab-map) for the exact package, view, state, and control mapping.

The examples are for **one** original X-WR-4R3 device per generated namespace. Device protocol calls were exercised on an X-WR-4R3-E running firmware **2.75c**; other models and firmware have not been verified. On 2026-12-19, Modbus ON/OFF and timed pulse, XML `stateFull.xml` ON/OFF/state/preset pulse, and HTTP command-service ON/OFF/pulse passed. Final cleanup used Modbus to set all four relays OFF; direct device XML and Home Assistant state agreed that all four were OFF. These were device-protocol observations, not evidence that the refactored repository package has been loaded into Home Assistant. The former flat Modbus package was schema/entity-checked on Core 2026.12.2, but the final generated merged package has not been loaded as a complete set during this repo work.

## Safety and security

- Test with nothing connected before using loads. The four outputs are relay contacts, not mains-rated smart plugs. Check the label and manufacturer specifications for your exact model, supply, load, and wiring. Use a qualified installer where appropriate. Do not use for life-safety or hazardous applications.
- ON/OFF controls **latch**. A pulse energizes the relay and subsequently turns it off, even if it was already on. Another command may cancel a running pulse; repeating a pulse can extend it. Do not rely on Home Assistant alone for safety interlocks.
- Modbus TCP and the HTTP/XML control interface are unencrypted. The device disables Modbus when its control password is enabled. Keep it on a trusted isolated network; restrict ports 80 and 502 to the Home Assistant host, use a VPN for remote access, and do not forward them to the Internet. Change the setup password on each device.
- Relay state is device-reported coil/XML state, not independent proof that contacts or the attached equipment operated. Short pulses can finish between polls.
- HTTP/XML command GET requests change physical outputs. Do not place command URLs in links, bookmarks, dashboards, or pages that may be prefetched, crawled, or cached. The examples call them only as Home Assistant actions.

## Setup

1. Connect the device and ensure the Home Assistant host can route to it. Its factory IP is `192.168.1.2`; check for address conflicts before connecting it. Set a unique static IP in the device network settings. Network changes require the device to be power-cycled. The original manual states that DHCP is not supported.
2. Set a unique setup password. Leave the optional **control** password disabled for Modbus and apply the network restrictions above. Record device credentials privately, never in a package or public issue.
3. Back up the Home Assistant configuration. Enable [packages](https://www.home-assistant.io/docs/configuration/packages/) if needed. Add `packages: !include_dir_named packages` under the existing `homeassistant:` key; do not create a second `homeassistant:` key or replace existing settings.
4. Use [the generator](#multi-device-generator) or copy the committed [`rendered/default/`](rendered/default/) set. Each generated device directory has one complete `webrelay_quad.yaml` plus only the selected dashboard view files. Do not copy the readable split source components as separate packages alongside that merged file.
5. Replace every `192.0.2.10` documentation-only sample IP in the generated/committed package with the real device IP. `192.0.2.10` is an intentionally reserved TEST-NET-1 replacement value; it is not the tested device and must not be left in a live package. The repository intentionally does not publish the tested private IP.
6. In Home Assistant, run the configuration check and restart. Inspect actual entity IDs in Developer Tools > States. Script entity IDs need not equal their YAML keys when aliases differ: on the confirmed Modbus installation, `webrelay_set_all` appeared as `script.webrelay_set_all_relays`, while the pulse and all-off scripts retained `script.webrelay_pulse` and `script.webrelay_all_off`.
7. With loads disconnected, set pulse durations deliberately and test each command. The input helpers initialize to **1.5 seconds**; edit them before testing another duration. Verify actual device behavior and OFF state after pulses. Values can be restored across restarts when Home Assistant has previous state.
8. Append each selected generated view to the `views:` list of an existing dashboard using the raw dashboard editor, or replace an existing view with the same stable `path` during migration. Preserve unrelated views and do not append duplicate copies.

### Choose a transport

- **Modbus:** Use when Home Assistant should control relays and receive their coil state through one local integration. It requires port 502 and leaves the control password disabled. Timed pulses run on the device through Modbus FC16.
- **XML:** Use when state should come from `stateFull.xml`. The REST integration polls four `relayNstate` XML values every 10 seconds; Home Assistant supplies that response to these templates as a JSON string under `datavalues`, so each sensor uses `from_json`. ON/OFF and pulse commands use the same endpoint and return XML. Pulses shorter than 10 seconds can complete between polls and never appear in Home Assistant.
- **HTTP:** Use for command buttons when state polling is deliberately not needed. It is command-only, creates no status entities, sends no state requests, and its custom/preset pulse commands use the same validated `stateFull.xml` endpoint. Verify its output physically or with a separate feedback mechanism.

## Multiple devices

For each additional device, use a unique static IP and the generator. It performs the required namespacing across:

- integration/hub name;
- display names and every `unique_id`;
- helper keys and their entity references;
- script keys, aliases, and REST command names;
- URL values and any dashboard entity IDs.

Use an explicit effective namespace such as `garage_webrelay` or `gate_webrelay`; the entity name alone is not sufficient. The generator rejects duplicate effective namespaces and canonical IPs. Never connect multiple unconfigured units at the same factory IP. It renders configuration files; it is not an automatic Home Assistant installer.

### Multi-device generator

Copy [`devices.example.json`](devices.example.json) to `devices.local.json`, replace the documented addresses with each real local device IP, and run:

```powershell
python tools\generate_packages.py --config devices.local.json --output generated
```

The generator validates unique lower-case names, unique effective namespaces, and unique IPv4 addresses; rejects existing output; and emits one complete `webrelay_quad.yaml` plus only the selected dashboard files. Output names are `webrelay-quad-view.yaml`, `webrelay-xml-view.yaml`, and `webrelay-http-view.yaml` for the selected transports. Every package contains one shared four-helper set; XML/HTTP share one REST/script block; and no template-button entities are emitted. `devices.local.json` and `generated/` are ignored by Git. It performs no network or Home Assistant operations.

## Migrating an existing hybrid package

For an installation that already uses `/config/packages/webrelay_quad.yaml`, use the rendered default [migration package](rendered/default/webrelay_quad.yaml):

1. Stop loading changes temporarily and back up the current `/config/packages/webrelay_quad.yaml` to a directory outside the package include tree, for example `/config/manual-backups/webrelay_quad.yaml.bak`. Also back up the raw dashboard YAML.
2. Replace the existing `/config/packages/webrelay_quad.yaml` with the merged rendered package. Do **not** copy the split Modbus/XML/HTTP package files alongside it; that would define the same namespaces and integration keys more than once.
3. Replace only the existing three Lovelace view objects by matching their stable paths: `webrelay-quad`, `webrelay-xml`, and `webrelay-http`. Do not append duplicate copies of those views. Preserve unrelated dashboard views.
4. Replace every `192.0.2.10` in the merged package, run Home Assistant's configuration check, and verify entity IDs before any disconnected-load test.

The repository does not perform this deployment or edit the live dashboard.

## Interface reference

### Modbus TCP

The manual specifies port 502 and unit ID 255. Relay 1-4 are coils 0-3. FC01 reads, FC05 writes one coil, FC15 writes multiple coils, and FC16 pulses. Pulse addresses are 16, 18, 20, and 22; each takes two registers containing IEEE-754 float32 seconds, low word first. For example, 10 seconds is `[0x0000, 0x4120]`.

On the tested device, three concurrent Modbus clients worked; a fourth timed out. An idle connection closed after about 60 seconds, while 15-second polling kept a connection alive. These observations are not a guarantee for other firmware.

### HTTP and XML

`GET /stateFull.xml` returns the four `relayNstate` values with HTTP headers. Commands can use the same path with `?relayNState=0` (off), `1` (on), or `2` (pulse), optionally adding `&pulseTimeN=1.5`. Multiple relay parameters can be combined. `relayNState=5` toggled on the tested device but is undocumented in the supplied manual, so these examples do not use it.

The generated packages and documented commands are **GET-only** and share one native `rest_command`. At `2026-12-19T21:12:36Z` on firmware 2.75c, an empty POST and an empty-form POST to `/stateFull.xml`, both with no relay parameters, timed out at 5 seconds. Device state remained `0/1/0/0` before and after. These observations support only those safe no-command POST cases; controlled POST actuation was not tested and must not be reported as passing. Do not report either timeout as a successful command.

On the tested firmware, `/state.xml` returned XML without HTTP headers, which ordinary HTTP libraries rejected. Prefer `stateFull.xml`. Avoid `noReply=1`: the tested device executed the command but kept the connection open without a response. Home Assistant's REST representation exposes the `stateFull.xml` values as a JSON string with a `datavalues` object; the XML sensors therefore use `(value | from_json).datavalues.relayNstate`. The HTTP package intentionally ignores the response and exposes controls only.

Multiple relay parameters can be combined in one request, as documented by the existing state interface evidence. XML and HTTP all-off therefore issue one GET with `relay1State=0&relay2State=0&relay3State=0&relay4State=0`, not four separate requests.

Device configuration remains in its web setup pages. These examples do not configure network settings, passwords, relay labels, or firmware.

## Troubleshooting

- **Unavailable Modbus:** confirm routing and TCP port 502 from the Home Assistant host, the correct IP, and disabled control password. Check Home Assistant logs and connection limits.
- **Unavailable XML state:** request `http://DEVICE_IP/stateFull.xml` from a trusted local client and confirm the `relayNstate` tags appear. If the endpoint is reachable but the REST sensor is unavailable, check Home Assistant logs and the XML template.
- **XML pulse not shown:** the REST package polls every 10 seconds. A shorter pulse can occur entirely between polls even when the relay operated correctly; use physical or appropriately isolated external feedback.
- **HTTP has no status:** the HTTP package is intentionally command-only. A successful action creates no state entity and is not proof of contact operation.
- **POST command timed out:** do not retry a timed-out POST as though it were a supported fallback or resubmit it blindly. The repository has evidence only for empty/no-command POST requests; controlled POST actuation remains untested. Use the documented GET URL and then confirm the intended state independently.
- **Config check fails:** check YAML indentation and duplicate integration keys, helper IDs, script keys, hub names, entity IDs, or REST command names. Use one existing `homeassistant:` section and one selected package per device. Review the applicable [Modbus](https://www.home-assistant.io/integrations/modbus/) or [REST](https://www.home-assistant.io/integrations/rest/) documentation.
- **Modbus combined script missing / "Only one type can be specified":** keep `selector: {boolean: null}` for all four fields in `webrelay_set_all`. When loading packages, an empty mapping in `{boolean: {}}` can be discarded during merging, leaving an invalid empty selector. Run `script.reload` after correction and confirm the actual entity ID.
- **Modbus polling warning:** keep all four `scan_interval: 5` settings. Home Assistant warns that intervals below 5 seconds may cause stability issues. After a package change, run `modbus.reload` or restart Home Assistant.
- **Pulse not visible:** it may be shorter than the state polling interval. Observe the LED or use appropriately isolated external feedback; switch/sensor state is not confirmation of contact operation.
- **Button errors:** set a valid duration and inspect the script trace and logs. A missing or unavailable helper is not replaced with a default.

## Repository validation

Install the one development dependency and run the complete repository test suite:

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The checks cover duplicate YAML keys, XML `from_json` extraction, shared helpers and GET command references, combined all-off, direct dashboard actions, 1.5-second defaults, five-device generation, duplicate IP/effective-namespace rejection, unique IDs, every transport combination, local documentation links, referenced 1920x1080 PNG screenshots, and overwrite safety. They use temporary output only and do not load packages into Home Assistant or actuate a device.

## References

- [Original WebRelay-Quad product page and manufacturer support](https://controlbyweb.com/original-webrelay-quad/)
- [Home Assistant Modbus integration](https://www.home-assistant.io/integrations/modbus/)
- [Home Assistant REST integration](https://www.home-assistant.io/integrations/rest/)
- [Home Assistant configuration packages](https://www.home-assistant.io/docs/configuration/packages/)
