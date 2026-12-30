"""Aggregate step samples without double-counting waiting time counters."""
import csv
import json
from math import fsum
from pathlib import Path
from statistics import mean


def average(values: list) -> float | None:
    return mean(values) if values else None


class Collector:
    def __init__(self, planned: int, step: float):
        self.planned, self.dt = planned, step
        self.starts, self.trips, self.rows = {}, {}, []
        self.teleports = set()
        self.wait = self.co2 = 0.
        self.samples = self.speed_sum = 0

    def record(self, obs: dict) -> None:
        t = obs["time"]
        for key in obs["departed"]:
            self.starts[key] = t - self.dt
        for key in obs["arrived"]:
            self.trips[key] = t - self.dt - self.starts[key]
        self.teleports.update(obs["teleports"])
        vehicles = list(obs["vehicles"].values())
        speeds = [v["speed"] for v in vehicles if v["speed"] >= 0]
        halted = sum(speed < .1 for speed in speeds)
        self.wait += halted * self.dt
        self.speed_sum += fsum(speeds)
        self.samples += len(speeds)
        self.co2 += fsum(max(0, v["co2"]) for v in vehicles) * self.dt
        self.rows.append(dict(time_s=t, active=len(speeds), departed=len(obs["departed"]),
                              arrived=len(obs["arrived"]), mean_speed_mps=average(speeds),
                              mean_queue_vehicles=mean(l["queue"] for l in obs["lanes"].values()),
                              halted=halted, waiting_vehicle_s=self.wait, co2_mg=self.co2,
                              teleport_starts=len(obs["teleports"])))

    def summary(self) -> dict:
        end = self.rows[-1]["time_s"]
        unfinished = self.starts.keys() - self.trips.keys()
        return dict(duration_s=end, planned=self.planned, departed=len(self.starts),
                    arrived=len(self.trips), incomplete=self.planned-len(self.trips),
                    not_departed=self.planned-len(self.starts), in_flight=len(unfinished),
                    active_end=self.rows[-1]["active"], teleported_vehicles=len(self.teleports),
                    mean_speed_mps=self.speed_sum/self.samples if self.samples else None,
                    mean_queue_vehicles=mean(r["mean_queue_vehicles"] for r in self.rows),
                    peak_halted=max(r["halted"] for r in self.rows),
                    waiting_vehicle_s=self.wait, co2_mg=self.co2,
                    mean_completed_trip_s=average(list(self.trips.values())),
                    unfinished_elapsed_vehicle_s=sum(end-self.starts[k] for k in unfinished))

    def export(self, folder: Path) -> None:
        from matplotlib.figure import Figure

        with (folder / "timeseries.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.rows[0])
            writer.writeheader()
            writer.writerows(self.rows)
        (folder / "summary.json").write_text(json.dumps(self.summary(), indent=2))
        (folder / "completed_trips_s.json").write_text(json.dumps(self.trips, indent=2))
        for key, name, label in [
            ("active", "volume", "Active vehicles"),
            ("mean_queue_vehicles", "queue", "Halted vehicles per road lane"),
            ("waiting_vehicle_s", "waiting", "Cumulative waiting (vehicle seconds)")]:
            fig = Figure(figsize=(8, 4), layout="constrained", facecolor="#10141c")
            ax = fig.subplots()
            ax.set_facecolor("#10141c")
            ax.plot([r["time_s"] for r in self.rows], [r[key] for r in self.rows],
                    color="#FF6B35")
            ax.set_title(label, loc="left", color="white")
            ax.set_xlabel("Simulation time (s)", color="white")
            ax.tick_params(colors="white")
            ax.grid(alpha=.15)
            ax.set_ylim(bottom=0)
            fig.savefig(folder / f"{name}.png", dpi=150)
