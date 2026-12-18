# WebRelay-Quad and Home Assistant

Control an original ControlByWeb WebRelay-Quad locally using Home Assistant's built-in Modbus integration. This is an independent community example, not a ControlByWeb product.

The configuration is for **one** original X-WR-4R3 device. Protocol calls were exercised from Windows on an X-WR-4R3-E running firmware 2.75c; other models and firmware have not been verified. Package loading/schema and entity creation have been confirmed on Home Assistant Core 2026.12.2. Live Home Assistant-to-relay switch and pulse operation remains **unverified** pending network commissioning; the earlier protocol checks are not Home Assistant actuator tests.

## Safety and security

- Test with nothing connected before using loads. The four outputs are relay contacts, not mains-rated smart plugs. Check the label and manufacturer specifications for your exact model, supply, load, and wiring. Use a qualified installer where appropriate. Do not use for life-safety or hazardous applications.
- ON/OFF switches **latch**. A pulse energizes the relay and subsequently turns it off, even if it was already on. Another command may cancel a running pulse; repeating a pulse can extend it. Do not rely on Home Assistant alone for safety interlocks.
- Modbus TCP and the HTTP control interface are unencrypted. This device disables Modbus when its control password is enabled. Keep it on a trusted isolated network; restrict ports 80 and 502 to the Home Assistant host, use a VPN for remote access, and do not forward them to the Internet. Change the setup password on each device.
- Relay state is the device-reported **coil state**, not independent proof that contacts or the attached equipment operated. Short pulses can finish between Home Assistant's polls.

## Setup

1. Connect the device and ensure the Home Assistant host can route to it. Its factory IP is `192.168.1.2`; check for address conflicts before connecting it. Set a unique static IP in the device network settings. Network changes require the device to be power-cycled. The original manual states that DHCP is not supported.
2. Set a unique setup password. Leave the optional **control** password disabled if using Modbus, and apply the network restrictions above. Record the device's setup credentials privately, never in the package or a public issue.
3. Back up your Home Assistant configuration. Enable [packages](https://www.home-assistant.io/docs/configuration/packages/) if not already enabled. Add `packages: !include_dir_named packages` under the existing `homeassistant:` key; do not create a second `homeassistant:` key or replace other existing settings.
4. Copy [`webrelay_quad.yaml`](webrelay_quad.yaml) to `/config/packages/webrelay_quad.yaml` and change `host` and the optional preset-pulse URL to the device's actual IP. Merge carefully if your installation already has Modbus hubs or matching entity IDs. Do not overwrite existing configuration.
5. In Home Assistant, check configuration and restart. Find the four WebRelay switches, four pulse-duration helpers, four pulse buttons, all-off button, and three scripts. Check their actual entity IDs in Developer Tools > States and adjust package action references and dashboard entities if needed. Before pressing a pulse button, set each duration deliberately; the helper's first value is its minimum, 0.1 seconds. Values are restored across restarts when Home Assistant has a previous state.
6. With loads disconnected, test each switch and pulse and verify the actual device response. Append the example [`dashboard-view.yaml`](dashboard-view.yaml) to the `views:` list in an existing dashboard using the raw dashboard editor; preserve all existing views and adjust entity IDs to match your installation.

The package provides four switches, four adjustable pulse buttons, an all-off button, three scripts (YAML keys `webrelay_pulse`, `webrelay_set_all`, and `webrelay_all_off`), and an optional HTTP action for the device's configured preset pulse. `webrelay_pulse` uses relay numbers 1–4 and seconds 0.1–86400; it rejects invalid inputs. A Modbus pulse is timed on the device, not by a Home Assistant delay.

Do not assume script entity IDs always equal their YAML keys. On the confirmed installation, the combined script with YAML key `webrelay_set_all` appeared as `script.webrelay_set_all_relays`, derived from its alias; the other two were `script.webrelay_pulse` and `script.webrelay_all_off`. Use your installation's actual IDs in script dialogs, dashboard actions, and automations.

For several devices, assign each a unique IP and copy the package with **unique hub name, names, unique IDs, helper IDs, scripts, template references, REST command names and dashboard entity IDs**. Never connect multiple unconfigured units at the same factory IP. Test each independently. This is an example, not an automatic multi-device installer.

## Interface reference

### Modbus TCP

The manual specifies port 502 and unit ID 255. Relay 1–4 are coils 0–3. FC01 reads, FC05 writes one coil, FC15 writes multiple coils, and FC16 pulses. The pulse addresses are 16, 18, 20, and 22; each takes two registers containing IEEE-754 float32 seconds, low word first. For example, 10 seconds is `[0x0000, 0x4120]`.

On the tested device, three concurrent Modbus clients worked; a fourth timed out. An idle connection closed after about 60 seconds, while 15-second polling kept a connection alive. These observations are not a guarantee for other firmware.

### HTTP/XML

`GET /stateFull.xml` returns the four `relayNstate` values with HTTP headers. Commands can use the same path with `?relayNState=0` (off), `1` (on), or `2` (pulse), optionally adding `&pulseTimeN=1.5`. Multiple relay parameters can be combined. `relayNState=5` toggled on the tested device but is undocumented in the supplied manual.

On the tested firmware, `/state.xml` returned XML without HTTP headers, which ordinary HTTP libraries rejected. Prefer `stateFull.xml`. Avoid `noReply=1`: the tested device executed the command but kept the connection open without a response. These GET requests **change physical outputs**; do not put command URLs in links likely to be prefetched, crawled, or cached.

Device configuration remains in its web setup pages; this example does not configure network settings, passwords, relay labels, or firmware.

## Troubleshooting

- **Unavailable:** confirm routing and TCP port 502 from the Home Assistant host, the correct IP and disabled control password. Check Home Assistant logs and connection limits.
- **Config check fails:** check YAML indentation and duplicate integration keys, entity IDs, or hub names; use one existing `homeassistant:` section. Review the current [Modbus documentation](https://www.home-assistant.io/integrations/modbus/).
- **Combined script missing / "Only one type can be specified":** keep `selector: {boolean: null}` for all four fields in `webrelay_set_all`. When loading packages, an empty mapping in `{boolean: {}}` can be discarded during merging, leaving an invalid empty selector. After correcting an existing package, run `script.reload` and confirm that the script was created using its actual entity ID.
- **Modbus polling warning:** keep all four `scan_interval: 5` settings (seconds). Home Assistant warns that intervals below 5 seconds may cause stability issues. After changing an existing package, run `modbus.reload` or restart Home Assistant.
- **Pulse not visible:** the pulse may be shorter than the polling interval. Observe the LED or use appropriately isolated external feedback; a switch state is not confirmation of contact operation.
- **Button errors:** set a valid duration and inspect the script trace and logs. A missing or unavailable helper is not substituted with a default.

## References

- [Original WebRelay-Quad product page and manufacturer support](https://controlbyweb.com/original-webrelay-quad/)
- [Home Assistant Modbus integration](https://www.home-assistant.io/integrations/modbus/)
- [Home Assistant configuration packages](https://www.home-assistant.io/docs/configuration/packages/)
