import random
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "ww6qBaucxBwjayawxEr7zfDfJnR9abHAAqoy0RX7fgGdxEnJH4ibjASvWcN-DHBf2HIC64SATCqBgTHaErbW-Q=="
INFLUX_ORG = "srh"
INFLUX_BUCKET = "production_line"


@dataclass
class LineState:
    status: str = "STOPPED"  # RUNNING, STOPPED, FAULTED
    fault_reason: str = "NONE"
    last_defect_reason: str = "NONE"
    temperature_c: float = 24.0
    good_parts: int = 0
    defective_parts: int = 0
    unit_id: int = 0


def simulate_unit(state: LineState) -> tuple[bool, str]:
    """Run one ink marker through 4 stations; return (is_good, reason)."""
    if random.random() < 0.07:
        state.status = "FAULTED"
        state.fault_reason = "Cap press actuator pressure drop"
        return False, state.fault_reason

    state.temperature_c = round(
        min(65.0, max(22.0, state.temperature_c + random.uniform(-0.7, 1.1))), 2
    )
    if state.temperature_c > 55.0:
        state.status = "FAULTED"
        state.fault_reason = f"Over-temperature ({state.temperature_c} C)"
        return False, state.fault_reason

    # 4-station marker checks: 1. Body feed, 2. Ink & tip, 3. Cap press, 4. QC check
    checks = [
        ("Body cracked or deformed", 0.03),
        ("Tip misaligned or ink fill low", 0.04),
        ("Cap crooked or missing", 0.03),
    ]
    for reason, prob in checks:
        if random.random() < prob:
            return False, reason
    return True, "NONE"


def write_telemetry(write_api, state: LineState) -> None:
    point = (
        Point("marker_line")
        .tag("line_id", "line_01")
        .tag("product", "ink_marker")
        .field("state", state.status)
        .field("temperature_c", float(state.temperature_c))
        .field("good_parts", int(state.good_parts))
        .field("defective_parts", int(state.defective_parts))
        .field("last_defect_reason", state.last_defect_reason)
        .field("fault_reason", state.fault_reason)
    )
    write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=point)


class ProductionLineHMI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Ink Marker Production Line - HMI")
        self.root.geometry("460x310")

        self.state = LineState()
        self.lock = threading.Lock()
        self.stop_thread = False

        self.client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

        self._build_ui()
        self._push_telemetry()

        self.worker = threading.Thread(target=self._simulation_loop, daemon=True)
        self.worker.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        pad = {"padx": 12, "pady": 6}

        ttk.Label(
            self.root,
            text="Marker Assembly Line Control (HMI)",
            font=("Segoe UI", 13, "bold"),
        ).pack(pady=(12, 6))

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(pady=4)

        ttk.Button(btn_frame, text="Start", command=self.start_line).grid(
            row=0, column=0, padx=6
        )
        ttk.Button(btn_frame, text="Stop", command=self.stop_line).grid(
            row=0, column=1, padx=6
        )
        ttk.Button(btn_frame, text="Reset", command=self.reset_line).grid(
            row=0, column=2, padx=6
        )

        info = ttk.Frame(self.root)
        info.pack(fill="both", expand=True, **pad)

        self.lbl_state = ttk.Label(
            info, text="State: STOPPED", font=("Segoe UI", 11, "bold")
        )
        self.lbl_state.pack(anchor="w", pady=2)

        self.lbl_temp = ttk.Label(info, text="Temperature: 24.00 °C")
        self.lbl_temp.pack(anchor="w", pady=2)

        self.lbl_parts = ttk.Label(info, text="Good Parts: 0 | Defective Parts: 0")
        self.lbl_parts.pack(anchor="w", pady=2)

        self.lbl_defect = ttk.Label(info, text="Last Defect: NONE", wraplength=420)
        self.lbl_defect.pack(anchor="w", pady=2)

        self.lbl_fault = ttk.Label(
            info, text="Fault Error: NONE", foreground="green", wraplength=420
        )
        self.lbl_fault.pack(anchor="w", pady=4)

    def _push_telemetry(self) -> None:
        try:
            write_telemetry(self.write_api, self.state)
        except Exception as exc:
            self.root.after(
                0,
                lambda: self.lbl_fault.config(
                    text=f"InfluxDB Write Error: {exc}", foreground="red"
                ),
            )

    def start_line(self) -> None:
        with self.lock:
            if self.state.status != "FAULTED":
                self.state.status = "RUNNING"
                self.state.fault_reason = "NONE"
            self._push_telemetry()
        self._refresh_ui()

    def stop_line(self) -> None:
        with self.lock:
            if self.state.status != "FAULTED":
                self.state.status = "STOPPED"
            self._push_telemetry()
        self._refresh_ui()

    def reset_line(self) -> None:
        with self.lock:
            self.state.status = "STOPPED"
            self.state.fault_reason = "NONE"
            self.state.last_defect_reason = "NONE"
            self.state.temperature_c = 24.0
            self.state.good_parts = 0
            self.state.defective_parts = 0
            self.state.unit_id = 0
            self._push_telemetry()
        self._refresh_ui()

    def _simulation_loop(self) -> None:
        while not self.stop_thread:
            time.sleep(0.6)
            with self.lock:
                if self.state.status != "RUNNING":
                    continue

                self.state.unit_id += 1
                is_good, reason = simulate_unit(self.state)

                if self.state.status == "FAULTED":
                    self.state.defective_parts += 1
                    self.state.last_defect_reason = reason
                    print(f"Unit #{self.state.unit_id}: FAULTED -> {reason}")
                elif is_good:
                    self.state.good_parts += 1
                    print(
                        f"Unit #{self.state.unit_id}: OK (Good: {self.state.good_parts})"
                    )
                else:
                    self.state.defective_parts += 1
                    self.state.last_defect_reason = reason
                    print(f"Unit #{self.state.unit_id}: DEFECTIVE -> {reason}")

                self._push_telemetry()

            self.root.after(0, self._refresh_ui)

    def _refresh_ui(self) -> None:
        self.lbl_state.config(text=f"State: {self.state.status}")
        self.lbl_temp.config(text=f"Temperature: {self.state.temperature_c:.2f} °C")
        self.lbl_parts.config(
            text=f"Good Parts: {self.state.good_parts} | Defective Parts: {self.state.defective_parts}"
        )
        self.lbl_defect.config(text=f"Last Defect: {self.state.last_defect_reason}")

        if self.state.status == "FAULTED":
            self.lbl_fault.config(
                text=f"Fault Error: {self.state.fault_reason} (Press Reset, then Start)",
                foreground="red",
            )
        else:
            self.lbl_fault.config(text="Fault Error: NONE", foreground="green")

    def _on_close(self) -> None:
        self.stop_thread = True
        try:
            self.write_api.close()
            self.client.close()
        finally:
            self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ProductionLineHMI(root)
    root.mainloop()
