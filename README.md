1. Production Line Concept & Simulation

This project models a four-station ink marker assembly line in Python (simulation.py) to simulate real-time manufacturing operations, quality tracking, and fault handling. As markers move through the line, the simulation tracks operating state (STOPPED, RUNNING, FAULTED), line temperature in degrees Celsius, cumulative good and defective part counts, and specific defect or fault causes such as cap press actuator pressure drop or tip alignment/ink fill issues.

2. HMI Control & Time-Series Telemetry

A tkinter Human-Machine Interface (ProductionLineHMI) gives operators direct Start, Stop, and Reset controls alongside live readouts for state, temperature, good/defective parts, last defect, and fault alerts. Every simulation step and operator action writes telemetry points (marker_line) into an InfluxDB production_line bucket (organization srh), giving a time-series log of how the line behaves over time.


3. Containerized Monitoring & Visualization

InfluxDB and Grafana run locally in containers managed by docker-compose.yml, while the source code and compose configuration are version-controlled on GitHub ([https://github.com/Prathamsethi3005/marker-production-line](https://github.com/Prathamsethi3005/marker-production-line)). Grafana connects to InfluxDB via Flux queries to visualize line temperature, good versus defective parts produced, and machine state and defect details in real time.

4. Engineering Evaluation & Future Work

Keeping the simulation logic, HMI controls, InfluxDB storage, and Grafana visualization cleanly separated made testing fault recovery and dashboard queries straightforward during development. Future improvements could add individual station cycle timers, automated Grafana alert rules, and environment-based configuration, while deploying a system like this on a real factory floor would require physical PLC/sensor I/O, hardware safety interlocks, and network security hardening.
