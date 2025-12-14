from __future__ import annotations
from dataclasses import dataclass
import time

@dataclass
class VehicleState:
    speed_kph: float
    rpm: int
    gear: int           # 0=P,1=R,2=N,3=D
    batt_v: float
    coolant_c: int
    steer_deg: float
    left: bool
    right: bool
    door_open: bool
    lane_left: bool
    lane_right: bool
    collision: bool


class SimSource:
    def __init__(self):
        # --- vehicle state ---
        self.speed = 0.0
        self.rpm = 800
        self.gear = 0
        self.steer = 0.0

        # continuous driver inputs (0.0~1.0)
        self.throttle = 0.0
        self.brake_pedal = 0.0

        # --- body / adas ---
        self.left = False
        self.right = False
        self.door_open = False
        self.lane_left = False
        self.lane_right = False
        self.collision = False

        # environment
        self._coolant = 85.0
        self._batt = 12.6

        # timing
        self._last_t = time.time()

    # ========= Driver Inputs =========
    def set_gear(self, g: int):
        self.gear = g
        if g == 0:  # P
            self.speed = 0.0
            self.throttle = 0.0
            self.brake_pedal = 0.0

    def set_throttle(self, x: float):
        self.throttle = max(0.0, min(1.0, x))

    def set_brake(self, x: float):
        self.brake_pedal = max(0.0, min(1.0, x))

    # 버튼식 입력(기존 accel/brake도 유지)
    def accel(self, dv: float = 0.15):
        self.set_throttle(self.throttle + dv)

    def brake(self, dv: float = 0.20):
        self.set_brake(self.brake_pedal + dv)

    def release_pedals(self):
        self.set_throttle(0.0)
        self.set_brake(0.0)

    def set_steer(self, deg: float):
        self.steer = max(-30.0, min(30.0, deg))

    # ========= Toggles =========
    def toggle_left(self):
        self.left = not self.left
        if self.left:
            self.right = False

    def toggle_right(self):
        self.right = not self.right
        if self.right:
            self.left = False

    def toggle_door(self):  self.door_open = not self.door_open

    def trigger_lane_left(self):
        self.lane_left = True
        self.lane_right = False

    def trigger_lane_right(self):
        self.lane_right = True
        self.lane_left = False

    def clear_lane(self):
        self.lane_left = False
        self.lane_right = False

    def trigger_collision(self): self.collision = True
    def clear_collision(self):   self.collision = False

    # ========= Main update =========
    def read(self) -> VehicleState:
        now = time.time()
        dt = max(0.001, min(0.2, now - self._last_t))
        self._last_t = now

        # ---- simple longitudinal dynamics ----
        # accel/brake in m/s^2 style (tuned for "feel")
        # D/R: throttle produces acceleration; brake produces decel
        # P: locked
        # N: free rolling down (we keep it simple)
        a = 0.0
        if self.gear in (1, 3):  # R or D
            a += 4.0 * self.throttle
            a -= 7.0 * self.brake_pedal
            # drag
            a -= 0.02 * self.speed
        elif self.gear == 2:  # N
            a -= 0.03 * self.speed  # coasting drag
        else:  # P
            a = 0.0
            self.speed = 0.0

        # integrate speed (kph)
        self.speed = max(0.0, min(200.0, self.speed + a * dt * 3.6))

        # pedal auto-release (optional "spring")
        self.throttle *= (1.0 - 2.0 * dt)
        self.brake_pedal *= (1.0 - 3.0 * dt)
        self.throttle = max(0.0, self.throttle)
        self.brake_pedal = max(0.0, self.brake_pedal)

        # ---- RPM model ----
        if self.gear == 0:  # P
            self.rpm = 800
        elif self.gear == 2:  # N: throttle increases RPM but not speed much
            self.rpm = int(900 + 3500 * self.throttle)
        else:  # D/R
            self.rpm = int(800 + self.speed * 35 + 800 * self.throttle)

        self.rpm = max(700, min(8000, self.rpm))

        # ---- environment model ----
        # coolant: slow response (first-order)
        target_coolant = 85.0 + 0.12 * self.speed + 0.0005 * self.rpm
        self._coolant += (target_coolant - self._coolant) * (0.5 * dt)
        coolant = int(max(-40, min(125, self._coolant)))

        # battery: base + load drops (blinkers/door/events)
        load = 0.0
        if self.left or self.right: load += 0.08
        if self.door_open: load += 0.04
        if self.lane_left or self.lane_right: load += 0.03
        if self.collision: load += 0.15

        target_batt = 12.6 - 0.0025 * self.speed - load
        self._batt += (target_batt - self._batt) * (1.2 * dt)
        batt = max(10.5, min(13.2, self._batt))

        return VehicleState(
            speed_kph=self.speed,
            rpm=self.rpm,
            gear=self.gear,
            batt_v=batt,
            coolant_c=coolant,
            steer_deg=self.steer,
            left=self.left,
            right=self.right,
            door_open=self.door_open,
            lane_left=self.lane_left,
            lane_right=self.lane_right,
            collision=self.collision,
        )
