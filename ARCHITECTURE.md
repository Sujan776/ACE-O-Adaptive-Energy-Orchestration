# ACE-O Architecture

## Functional blocks

1. **Input acquisition:** GP26, GP27 and GP28 are read as 16-bit ADC values.
2. **Scaling:** ADC readings are mapped to irradiance, grid voltage and load current assumptions.
3. **Power estimation:** Solar power is estimated from rated PV power and irradiance. Load power is estimated from voltage × current.
4. **Energy management:** Demand is divided into critical and flexible portions. Solar is used first; the battery is then discharged or charged within model limits; grid import supplies remaining demand.
5. **Alert detection:** Battery SOC, grid voltage, load demand and emergency mode determine alert states.
6. **Local interface:** SSD1306 displays PV, load, battery SOC, grid import and operating status. The buzzer signals emergency mode or low battery.
7. **Telemetry:** A JSON payload is published every two seconds to the MQTT telemetry topic.

## Control inputs

| Input | Pin | Meaning |
|---|---:|---|
| PV ADC | GP26 | 0–1000 W/m² simulated irradiance |
| Voltage ADC | GP27 | 210–240 V simulated grid voltage |
| Current ADC | GP28 | 0–10 A simulated load current |
| Flexible-load button | GP14 | Enables/disables flexible demand |
| Emergency button | GP15 | Toggles emergency mode |

## Model assumptions

- PV rated power: 3000 W
- Battery capacity: 10000 Wh
- Battery maximum charge/discharge power: 2000 W
- Initial SOC: 65%
- SOC operating limits: 10–95%
- Charge efficiency: 95%
- Discharge efficiency: 95%
- Grid carbon intensity: 0.70 kg CO₂/kWh

These are prototype assumptions and can be changed in `main.py`.
