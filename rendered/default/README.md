# Default WebRelay all-tabs deployment

This is a rendered one-device package set using the repository's safe `192.0.2.10` replacement address. Its Modbus hub and switch entities preserve the existing live namespace where practical: `webrelay_quad` and `switch.webrelay_quad_relay_1` through `switch.webrelay_quad_relay_4`.

## Home Assistant package layout

Copy the one complete package into `/config/packages/`; do not load the source split components alongside it:

| Source | Suggested Home Assistant target |
| --- | --- |
| [`webrelay_quad.yaml`](webrelay_quad.yaml) | `/config/packages/webrelay_quad.yaml` |

Replace `192.0.2.10` in that package with the real device address. The package includes one four-helper set and one shared service:

```yaml
rest_command.webrelay_http_get
```

The service receives a `query` string and builds one GET to `/stateFull.xml?{{ query }}`. XML and HTTP all-off use the combined query `relay1State=0&relay2State=0&relay3State=0&relay4State=0`. Every command script captures the response and stops on non-2xx status.

## Dashboard deployment

For a new dashboard, append the selected view files to the destination dashboard's `views:` list, preserving unrelated views. For the migration case below, replace the matching existing views rather than appending duplicates:

| View | Title | `path` |
| --- | --- | --- |
| [`webrelay-quad-view.yaml`](webrelay-quad-view.yaml) | `WebRelay · Modbus` | `webrelay-quad` |
| [`webrelay-xml-view.yaml`](webrelay-xml-view.yaml) | `WebRelay · XML` | `webrelay-xml` |
| [`webrelay-http-view.yaml`](webrelay-http-view.yaml) | `WebRelay · HTTP` | `webrelay-http` |

The XML tab polls `stateFull.xml` every 10 seconds. The HTTP tab is command-only and intentionally has no status entities. POST is not used by these packages.

For an existing hybrid `/config/packages/webrelay_quad.yaml`, back it up outside `/config/packages/`, then replace it with [`webrelay_quad.yaml`](webrelay_quad.yaml). In Lovelace, replace only the three existing view objects at `webrelay-quad`, `webrelay-xml`, and `webrelay-http`; preserve unrelated views and do not append duplicate copies.

## Exact default identifiers

- **Shared service:** `rest_command.webrelay_http_get`, with call-data field `query`.
- **Modbus hub:** `webrelay_quad`.
- **Modbus state:** `switch.webrelay_quad_relay_1` through `switch.webrelay_quad_relay_4`.
- **Shared pulse helpers:** `input_number.webrelay_pulse_1` through `_4` for all tabs.
- **Modbus actions:** `script.webrelay_pulse`; package key `webrelay_set_all` (previous live entity observation: `script.webrelay_set_all_relays`); `script.webrelay_all_off`.
- **XML state:** `binary_sensor.webrelay_xml_relay_1` through `_4`.
- **XML/HTTP scripts:** `script.webrelay_http_set_relay`, `script.webrelay_http_pulse_relay`, `script.webrelay_http_pulse_preset`, and `script.webrelay_http_all_off`.

The dashboards use direct `perform-action` controls, so no `button.webrelay_*` template-wrapper entities are created.

Run the Home Assistant configuration check before loading, test with loads disconnected, and verify physical OFF state after pulses. This rendered set is repository configuration only; it is not evidence that these files were loaded into Home Assistant or that a relay was actuated.
