# WebRelay dashboard tabs

The repository contains three independent Home Assistant dashboard source views, one for each supported transport. Their names are **WebRelay · Modbus**, **WebRelay · XML**, and **WebRelay · HTTP**. The generator copies only the selected views into a device output directory as `webrelay-quad-view.yaml`, `webrelay-xml-view.yaml`, and `webrelay-http-view.yaml`.

Install the one generated package for the selected transport combination with its matching tabs. The transport implementations are independent: a Modbus switch is a stateful control, XML adds polled state, and HTTP is command-only. One generated package merges the shared four pulse helpers and, when needed, the single XML/HTTP GET/script block. Do not load the readable split component files alongside that merged package.

## Package-to-tab map

| Dashboard tab | Package | Dashboard YAML | State source | Controls |
| --- | --- | --- | --- | --- |
| [**WebRelay · Modbus**](../modbus/dashboard-view.yaml) | Generated merged package including [`modbus/webrelay_quad.yaml`](../modbus/webrelay_quad.yaml) | [`modbus/dashboard-view.yaml`](../modbus/dashboard-view.yaml) | Four Modbus coil-backed switches, polled every 5 seconds from coils 0-3 | Latched ON/OFF switches, adjustable timed pulses, and all-off |
| [**WebRelay · XML**](../xml/dashboard-view.yaml) | Generated merged package including [`xml/webrelay_quad.yaml`](../xml/webrelay_quad.yaml), shared helpers, and shared HTTP commands | [`xml/dashboard-view.yaml`](../xml/dashboard-view.yaml) | Four REST binary sensors parsed from `stateFull.xml`, polled every 10 seconds | ON/OFF actions, custom timed pulses, device-preset pulses, and all-off |
| [**WebRelay · HTTP**](../http/dashboard-view.yaml) | Generated merged package including shared helpers/HTTP commands; no source state component | [`http/dashboard-view.yaml`](../http/dashboard-view.yaml) | No Home Assistant state integration | ON/OFF actions, custom timed pulses, device-preset pulses, and all-off |

The dashboard YAML files have distinct `path` values (`webrelay-quad`, `webrelay-xml`, and `webrelay-http`), so they become separate tabs in Home Assistant. The default Modbus path preserves the existing bookmark/URL; namespaced generated variants derive a unique path from the namespace. Entity IDs are generated from the package's display names unless customized; inspect the actual IDs in Developer Tools > States after loading a package.

## Screenshots

These screenshots were captured at a **1920x1080 browser viewport**, with dark theme and the sidebar hidden, from a real Home Assistant 2026.12 installation. A temporary dashboard rendered the committed [`webrelay-quad-view.yaml`](../rendered/default/webrelay-quad-view.yaml), [`webrelay-xml-view.yaml`](../rendered/default/webrelay-xml-view.yaml), and [`webrelay-http-view.yaml`](../rendered/default/webrelay-http-view.yaml) from `rendered/default/`; the rendered view YAML was byte-identical to those repository files. The views used live Modbus switches, shared `input_number.webrelay_pulse_1` through `_4` helpers, and XML binary sensors. All four relays were OFF, and no command was sent while capturing.

**Layout only:** the final generated merged `webrelay_quad.yaml` from this branch has not been loaded on that installation, and these captures do not exercise the script actions behind the buttons. Split files remain source components, not separate deployable packages. Each page is taller than 1080 pixels, so its top and scrolled-to-end captures together show every card, including Relay 4 and **Turn all relays off**. The supplied PNGs are unchanged.

The displayed `1,5 s` uses the capture profile's comma decimal separator; the actual helper default is **1.5 seconds**. Friendly names come from that installation: `WebRelay relay 1 pulse` and `WebRelay XML Relay 1` match [`shared/pulse_helpers.yaml`](../shared/pulse_helpers.yaml) and the [XML source component](../xml/webrelay_quad.yaml), respectively (likewise for relays 2-4).

### WebRelay · Modbus

The Modbus tab has one sectioned card per relay:

- **Latched output and Modbus state** is a Home Assistant `switch`. Turning it on or off sends Modbus writes to the selected relay and the switch state comes from the device-reported coil.
- **Pulse duration** is one of the four shared `input_number.webrelay_pulse_N` helpers, initialized to 1.5 seconds.
- **Timed pulse** calls the shared Modbus pulse script. It writes the floating-point duration through FC16, so the device times the pulse; Home Assistant does not hold a delay timer.
- **Turn all relays off** calls the Modbus all-off script and writes all four coils off.

The switch state is not independent contact feedback. A pulse shorter than the 5-second poll interval can finish before Home Assistant observes the energized state.

![WebRelay Modbus tab, top of the page, showing relay switches and pulse controls at 1920x1080](images/webrelay-modbus-tab-1920x1080.png)

*1920x1080 — Modbus tab, top of the page.*

![WebRelay Modbus tab scrolled to the end, including Relay 4 and Turn all relays off at 1920x1080](images/webrelay-modbus-tab-bottom-1920x1080.png)

*1920x1080 — Modbus tab, bottom of the page.*

### WebRelay · XML

The XML tab has one sectioned card per relay:

- A binary sensor displays the relay state read from the `relayNstate` element in `GET /stateFull.xml`.
- **On** and **Off** call `rest_command` services that send `relayNState=1` and `relayNState=0`.
- **Pulse duration** selects a custom 0.1-86400 second duration.
- **Timed pulse** sends `relayNState=2` with `pulseTimeN`, and the command response is XML.
- **Device-preset pulse** sends `relayNState=2` without a custom duration, allowing the duration stored on the device to run.
- **Turn all relays off** sends one combined OFF query for all four relays.

XML and HTTP share the native GET service and four scripts from [`shared/http_commands.yaml`](../shared/http_commands.yaml). Dashboard buttons are direct dashboard actions into those scripts; there are no generated template-button entities. A command action does not optimistically change a binary sensor. The provided Home Assistant REST package polls every **10 seconds**. A pulse shorter than that interval can finish entirely between polls and be missed in Home Assistant even though the relay operated. Use physical or appropriately isolated external feedback when pulse visibility matters. All command URLs use `stateFull.xml`, which returned XML with valid HTTP headers on the tested firmware; `/state.xml` was not suitable for ordinary HTTP clients. In the verified Home Assistant REST representation, `value` is a JSON string containing a `datavalues` object; each sensor therefore reads `(value | from_json).datavalues.relayNstate`.

![WebRelay XML tab, top of the page, showing polled relay state and command controls at 1920x1080](images/webrelay-xml-tab-1920x1080.png)

*1920x1080 — XML tab, top of the page.*

![WebRelay XML tab scrolled to the end, including Relay 4 and Turn all relays off at 1920x1080](images/webrelay-xml-tab-bottom-1920x1080.png)

*1920x1080 — XML tab, bottom of the page.*

### WebRelay · HTTP

The HTTP tab is deliberately **command-only**:

- **On** and **Off** call `rest_command` services with `relayNState=1` or `relayNState=0`.
- **Pulse duration** uses the same shared `webrelay_pulse_N` helper as every other tab.
- **Timed pulse** calls the HTTP command service with `relayNState=2` and `pulseTimeN`.
- **Device-preset pulse** calls the HTTP command service with `relayNState=2` and no custom duration.
- **Turn all relays off** sends one combined OFF query for all four relays.

This transport is intentionally **command-only**. It does not poll `stateFull.xml`, create status entities, or infer a relay state from a successful command. XML and HTTP call the same shared `rest_command` and script API. Every command script captures the REST response, continues only for a 2xx status, and raises a stopping script error for non-2xx status; transport failures also stop at the action because retries/continuation are not enabled. Use the Modbus or XML tab when visible state is required; use an appropriately isolated physical indicator or external feedback to verify HTTP-only operation.

![WebRelay HTTP tab, top of the page, showing command-only relay and pulse controls at 1920x1080](images/webrelay-http-tab-1920x1080.png)

*1920x1080 — HTTP tab, top of the page.*

![WebRelay HTTP tab scrolled to the end, including Relay 4 and Turn all relays off at 1920x1080](images/webrelay-http-tab-bottom-1920x1080.png)

*1920x1080 — HTTP tab, bottom of the page.*

## HTTP method limit

The examples issue **GET** requests only. At `2026-12-19T21:12:36Z` on the X-WR-4R3-E running firmware 2.75c, two safe POST cases with **no relay parameters** were repeated:

- an empty POST request;
- an empty-form POST request.

Both timed out at 5 seconds, and device state remained `0/1/0/0` before and after. These are only no-command POST observations. Controlled POST actuation was not tested, so this evidence must not be extended into a POST command result. The provided packages remain GET-only and never treat a timeout as proof of success.

## Confirmation and safety behavior

Only each tab's **Turn all relays off** card uses a Home Assistant confirmation prompt. Individual ON, OFF, timed-pulse, and preset-pulse controls execute without an additional dialog. On/Off actions latch the output; a pulse ends by turning the relay off, even if that relay was already on. Another command may cancel a running pulse, and repeating a pulse can extend it.

Test with loads disconnected. The reported Modbus/XML state is not proof that contacts or connected equipment operated. The relay state can also change between polls. Do not use these commands, dashboards, or Home Assistant alone as safety interlocks, and do not use them for life-safety or hazardous applications. Ports 80 and 502 are unencrypted, so restrict local-network access and do not expose either port to the Internet.

## Verified on 2026-12-19

The live device verification covered the transport paths represented by these three tabs:

1. **Modbus:** exercised ON and OFF, then a timed pulse. The relay state followed the commands and the pulse ended OFF.
2. **XML:** read state from `stateFull.xml`; exercised ON, observed state ON, exercised OFF, observed state OFF, and sent a device-preset pulse. The pulse ended OFF.
3. **HTTP command service:** exercised ON and OFF and sent a timed pulse. The pulse ended OFF.
4. **Final cleanup:** Modbus set all four relays OFF in one FC15 operation. Direct device XML and Home Assistant state both confirmed all four were OFF.

The tested unit was an X-WR-4R3-E running firmware 2.75c. Other models and firmware remain unverified. These were device protocol observations. The refactored repository package files have not been loaded into Home Assistant as a complete set during this work; this does not replace each user's Home Assistant configuration check or a disconnected-load commissioning test. A later read-only Home Assistant observation using the corrected XML extraction showed relay 1 OFF, relay 2 ON, and relays 3 and 4 OFF, matching Modbus state at that read. No relay command was sent for that observation.

## Default identifiers and deployment

The committed [rendered all-tabs set](../rendered/default/README.md) is the default all-transports example. It preserves the existing Modbus namespace and contains one deployable merged package plus the three view files. Exact shared/service and transport identifiers are:

| Area | Exact identifiers |
| --- | --- |
| Shared GET service | `rest_command.webrelay_http_get`; call data field `query` |
| Modbus hub and state | `webrelay_quad`; `switch.webrelay_quad_relay_1` through `_4` |
| Shared pulse helpers | `input_number.webrelay_pulse_1` through `_4` for every transport |
| Modbus scripts | `script.webrelay_pulse`, YAML key `webrelay_set_all` (previously observed as `script.webrelay_set_all_relays`), and `script.webrelay_all_off` |
| XML state | `binary_sensor.webrelay_xml_relay_1` through `_4` |
| XML/HTTP scripts | `script.webrelay_http_set_relay`, `script.webrelay_http_pulse_relay`, `script.webrelay_http_pulse_preset`, `script.webrelay_http_all_off` |

The dashboard uses fixed `perform-action` controls directly, so there are no `button.webrelay_*` wrapper entities to install or rename. Modbus pulse, XML/HTTP set/pulse/preset, and each all-off action call the generic scripts above with fixed relay data.

## Replacement IP and private data

Source components use `192.0.2.10` as a deliberate documentation-only replacement. It belongs to the RFC 5737 TEST-NET-1 range and is not the tested device. For multiple devices, the safe [`tools/generate_packages.py`](../tools/generate_packages.py) generator accepts a private JSON list, validates unique names, unique effective namespaces, and unique IPv4 addresses, namespaces every entity/tab, and refuses overwrites. The live device's private address is intentionally not published in this repository or these instructions.

Do not put credentials, real private addresses, setup passwords, or command URLs in a public package, issue, screenshot, dashboard export, or automation trace. See the root [README safety and setup guidance](../README.md#safety-and-security) before commissioning a device.
