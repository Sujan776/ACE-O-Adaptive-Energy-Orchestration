# MQTT Telemetry Reference

## Broker and topics

- Broker: `broker.emqx.io`
- Pico W MQTT port: `1883`
- MQTT Tiles WebSocket endpoint: `wss://broker.emqx.io:8084/mqtt`
- Telemetry topic: `aceo/sujan/microgrid/telemetry`
- Status topic: `aceo/sujan/microgrid/status`

The public broker is shared. Use a unique topic prefix for public demonstrations and never send sensitive information.

## Example telemetry payload

```json
{
  "device": "ACE-O",
  "sequence": 42,
  "irradiance": 722.4,
  "grid_voltage": 225.2,
  "load_current": 3.1,
  "solar_power": 2167.2,
  "load_power": 702.8,
  "critical_load": 281.12,
  "flexible_load": 421.68,
  "battery_soc": 65.11,
  "battery_power": -14.2,
  "grid_power": 0.0,
  "curtailed_power": 0.0,
  "carbon_emission_kg": 0.0,
  "flexible_load_enabled": true,
  "emergency_mode": false,
  "battery_alert": "NORMAL",
  "grid_alert": "NORMAL",
  "load_alert": "NORMAL",
  "system_alert": "NORMAL",
  "status": "NORMAL"
}
```

Values above are illustrative; live values depend on the simulated ADC inputs and model state.

## Dashboard widget mapping

| Widget | JSON path | Unit / display |
|---|---|---|
| Solar Generation | `solar_power` | W |
| Battery SOC | `battery_soc` | % |
| Load Demand | `load_power` | W |
| Carbon Emissions | `carbon_emission_kg` | kg CO₂ |
| Energy Management Status | `status` | String |
| Grid Import | `grid_power` | W |
| Critical Load | `critical_load` | W |
| Battery Alert | `battery_alert` | String |
| Grid Alert | `grid_alert` | String |
| Load Alert | `load_alert` | String |
| Overall System Alert | `system_alert` | String |

For all telemetry widgets, subscribe to `aceo/sujan/microgrid/telemetry` and parse the payload as JSON. The status topic carries the plain-text connection message `ACE-O ONLINE`; it is not the operating-state field.
