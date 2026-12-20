# Weishaupt Modbus

A Home Assistant custom integration for monitoring and controlling compatible Weishaupt heat pumps via their built-in Modbus TCP interface.

The integration provides sensors and controls for values exposed by the heat pump, including heating circuits, domestic hot water, heat pump data, statistics, and configurable setpoints.

This integration is **not compatible with Weishaupt heat pumps that only provide the separate Weishaupt Modbus module/interface**. It requires the built-in Modbus TCP interface supported by the heat pump firmware.

For more information about Weishaupt heat pumps, see the [official Weishaupt website](https://www.weishaupt.de/).

## Supported devices

The following Weishaupt heat pump models are supported:

| Model | Modbus Profile | Bundled Power Map (Kennfeld) | Notes |
|---|---|---|---|
| **WBB 12** | Standard | `weishaupt_wbb12_kennfeld.json` | Full support |
| **WBB 20** | Standard | `weishaupt_wbb20_kennfeld.json` | Full support |
| **WSB 6-A-RME-AI** | WSB | `weishaupt_wsb6_kennfeld.json` | Generic 43101–43110 controls skipped |
| **WSB 8-A-RME-AI** | WSB | `weishaupt_wsb8_armea_kennfeld.json` | With firmware `WWP-CPU COM V5.2 R14`: read-only pump setpoints at 43103–43105 |
| **WSB 10-A-RME-AI** | WSB | — | Raw sensors/controls work; estimated thermal power unavailable without custom map |
| **WSB 12-A-RMD-AI** | WSB | `weishaupt_wsb12_kennfeld.json` | Generic 43101–43110 controls skipped |
| **WSB 15-A-RMD-AI** | WSB | `weishaupt_wsb15_armd_kennfeld.json` | Generic 43101–43110 controls skipped |
| **WSB 18-A-RMD-AI** | WSB | — | Raw sensors/controls work; estimated thermal power unavailable without custom map |
| **Unknown (standard profile)** | Standard | Manual selection optional | Fallback profile for compatible WBB/WWP controllers |

## Use cases

- **Monitoring & diagnostics**: Track flow/return temperatures, outside/intake temperatures, operating states, error/warning codes, and refrigeration circuit values.
- **Energy & COP tracking**: Feed daily/monthly/yearly heating, DHW, cooling, defrost, and electrical energy counters plus COP sensors into the Home Assistant Energy Dashboard.
- **Thermal output estimation**: Estimate current heat output (`W`) from power demand, intake temperature, and flow temperature using the model's power map (Kennfeld).
- **Automated heating & DHW control**: Adjust room setpoints, operating modes, party/pause timers, domestic hot water push, and PV surplus setpoints via automations (guarded by the `Modbus write access` safety switch).

## Installation

### HACS — recommended

This integration is available through HACS.

[![Open your Home Assistant instance and open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=OStrama&repository=weishaupt_modbus&category=Integration)

1. Open HACS in Home Assistant.
2. Search for **Weishaupt Modbus**.
3. Open the integration and select **Download**.
4. Restart Home Assistant.
5. Add **Weishaupt Modbus** through **Settings → Devices & services → Add Integration**.

### Manual installation

1. Create the following directory in your Home Assistant configuration directory:

   ```text
   custom_components/weishaupt_modbus
   ```

2. Copy the contents of the `custom_components/weishaupt_modbus` directory from this repository into the newly created directory.

3. Restart Home Assistant.

4. Add **Weishaupt Modbus** through **Settings → Devices & services → Add Integration**.

## Prerequisites

Before adding the integration, Modbus TCP must be enabled on the heat pump.

On supported devices, go to:

**User → Settings → Modbus TCP**

Enable:

**Parameter: On**

Configure the **Network** and **Netmask** according to your network.

The safest configuration is to allow only the IP address of your Home Assistant instance to connect to the heat pump.

For example:

```text
Network: 192.168.178.123
Netmask: 255.255.255.0
```

Alternatively, you can allow the complete local network if other devices also need to access the heat pump through Modbus TCP.

## Configuration

The integration is configured through the Home Assistant UI.

### Initial Setup & Reconfiguration

| Parameter | Required | Default | Description |
|---|---|---|---|
| **Host/IP address** | Yes | — | IP address or hostname of the Weishaupt heat pump. |
| **MAC address** | Yes | — | MAC address of the heat pump, used to uniquely identify the device (cannot be changed once configured). |
| **Port** | No | `502` | Modbus TCP port of the heat pump. |
| **Heat pump model** | No | `Unknown (standard profile)` | Full model name from the nameplate (e.g., `WSB 8-A-RME-AI`, `WBB 12`). Selects the Modbus register layout and automatic performance map. |
| **Controller firmware** | No | `Unknown` | Firmware version of the controller (e.g., `WWP-CPU COM V5.2 R14`). Enables verified revision-specific registers. |
| **Performance map (Kennfeld)** | No | `Automatic by model` | Selects automatic model-based mapping or a specific Kennfeld JSON file for thermal output estimation. |
| **2nd–5th heating circuit** | No | `false` | Enable optional heating circuits 2 through 5 if present on the heat pump. |
| **Enable experimental WebIf?** | No | `false` | Enables optional **experimental** WebIF support (username, password, token, mock data, and per-subsystem polling toggles). See the [WebIF setup guide](https://github.com/OStrama/weishaupt_modbus/wiki/Enable-Webif) for details. |

### Options

After setup, open **Settings → Devices & services → Weishaupt Modbus → Configure** to adjust runtime options:

| Option | Default | Range | Description |
|---|---|---|---|
| **Poll interval (seconds)** | `10` | `5`–`600` | How often Modbus registers are polled. |

### Power mapping

The integration can use a power-mapping file to calculate the heat output of the heat pump from the reported power demand, outside temperature, and water temperature.

Select the full model and the controller firmware in setup or **Reconfigure**. Automatic mode follows the model. A manually selected file takes priority and is kept on upgrade. Without a matching map the heat output estimate is unavailable. Measurements and controller COP still update.

The default profile keeps the existing register layout. Explicitly selecting a WSB skips generic heat pump controls at 43101–43110 because these addresses have different meanings. WSB 8-A-RME-AI with WWP-CPU COM V5.2 R14 exposes three read-only pump setpoints (heating, cooling, hot water) at 43103–43105. Unknown revisions do not enable these readings.

Register rules in [profiles.py](custom_components/weishaupt_modbus/profiles.py) match a set of exact model names and inclusive numeric firmware bounds. A two-part bound such as `(5, 3)` covers the whole release. A three-part bound also checks the revision. Please include model, firmware and observed register values when proposing a wider range.

If you have a power mapping for another Weishaupt model, contributions are welcome.

## Data updates

- **Modbus TCP**: All active Modbus subsystems (`system`, `heat_pump`, `heating_circuit`, `domestic_hot_water`, `second_heat_source`, `statistics`, `io`, and any enabled `heating_circuit2`–`5`) are polled in a single refresh cycle every **10 seconds** by default (configurable from **5 to 600 seconds** in **Options**). Reads are split into contiguous blocks of at most 5 registers per controller limits, and unsupported registers are automatically disabled after the initial setup probe.
- **WebIF (experimental)**: When enabled, the WebIF coordinator polls **one enabled category every 10 seconds** in round-robin order to avoid overloading the heat pump's web interface. Each field becomes available after its first valid reading. A missing or invalid field keeps its previous value with `wem_stale: true` and `wem_last_verified` (UTC) until confirmed again. Check freshness before using values in automations. Held values can enter statistics. The cache lasts until reload or restart. Each poll allows at most seven HTTP requests including login and redirects.

## Examples

### Trigger a 30-minute DHW boost on PV surplus

> **Note:** Writing to the heat pump requires the **Modbus write access** (`switch.<device>_modbus_write_access`) configuration switch to be turned on.

```yaml
alias: "Weishaupt DHW boost on PV surplus"
mode: single
triggers:
  - trigger: numeric_state
    entity_id: sensor.solar_export_power
    above: 2500
    for:
      minutes: 5
conditions:
  - condition: state
    entity_id: switch.system_modbus_write_access
    state: "on"
  - condition: numeric_state
    entity_id: sensor.domestic_hot_water_hot_water_temperature
    below: 48
actions:
  - action: select.select_option
    target:
      entity_id: select.domestic_hot_water_domestic_hot_water_push
    data:
      option: "30 min"
```

### Display the active Kennfeld SVG on a dashboard

When a Kennfeld with an accompanying SVG chart is active, the integration copies it to `/config/www/local/weishaupt_modbus_powermap.svg`. You can display it with a Picture card:

```yaml
type: picture
image: /local/local/weishaupt_modbus_powermap.svg
```

## Known limitations

- **External Modbus module unsupported**: Heat pumps that only expose Modbus via the separate Weishaupt Modbus gateway/module are not compatible; the built-in Modbus TCP interface is required.
- **Write protection lock**: All `number` and `select` write operations are blocked while the **Modbus write access** switch is `off`.
- **2nd heat source operating hours**: The controller always reports `0` for `electric_heater_1_operating_hours` and `electric_heater_2_operating_hours` via Modbus.
- **Unverified WSB pump registers**: On WSB models, registers `43101`–`43110` have model/firmware-specific meanings and are omitted unless matched by a verified rule (`WSB 8-A-RME-AI` with `WWP-CPU COM V5.2 R14`).
- **Missing Kennfeld curves**: `WSB 10-A-RME-AI` and `WSB 18-A-RMD-AI` do not yet have bundled power maps, so `thermal_power` remains `unavailable` unless a manual Kennfeld file is chosen.
- **Experimental WebIF**: WebIF support is experimental, uses round-robin polling, and does not validate credentials during the config flow.

## Troubleshooting

If the integration cannot connect to the heat pump, check the following:

- Modbus TCP is enabled on the heat pump.
- The IP address is correct.
- The configured Modbus TCP port is correct.
- The Home Assistant IP address is allowed by the heat pump's network configuration.
- The heat pump and Home Assistant are reachable on the network.
- If writes fail with a lock error, verify that the **Modbus write access** switch on the `System` device is turned **on**.

## Removal

To remove the integration:

1. Go to **Settings → Devices & services**.
2. Find **Weishaupt Modbus**.
3. Open the integration.
4. Select the three-dot menu.
5. Select **Delete**.

If the integration was installed manually, also remove:

```text
config/custom_components/weishaupt_modbus
```

from your Home Assistant configuration directory.

## Support

If you find this integration useful, consider supporting its development on Ko-fi:

[☕ Support me on Ko-fi](https://ko-fi.com/mad_one)

## Disclaimer

The developers of this integration are not affiliated with Weishaupt. This project is open source and was developed independently using publicly accessible information.

The integration is provided without warranty. Use it at your own risk and responsibility. The developers are not liable for damage resulting from the use of this integration.
