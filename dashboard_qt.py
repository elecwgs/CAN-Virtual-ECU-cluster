from __future__ import annotations
import sys
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QTextEdit, QGroupBox, QFrame, QSizePolicy
)

from sim_source import SimSource
import can_spec as spec
from gauges import DialGauge


def gear_text(g: int) -> str:
    return {0: "P", 1: "R", 2: "N", 3: "D", 4: "S"}.get(g, "?")


class Dashboard(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CAN Cluster MVP (No CARLA) - Hyundai/Kia Minimal + Keyboard")

        # ---- Theme (dark, minimal)
        self.setStyleSheet("""
            QWidget { background: #0f1117; color: #e6e8ee; }
            QGroupBox {
                border: 1px solid #2a2f3a;
                border-radius: 12px;
                margin-top: 10px;
                padding: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 14px;
                padding: 0 6px;
                color: #aab0bd;
                font-size: 12px;
            }
            QPushButton {
                background: #1b2030;
                border: 1px solid #2a2f3a;
                padding: 10px;
                border-radius: 10px;
            }
            QPushButton:hover { background: #232a3d; }
            QPushButton:pressed { background: #131826; }
            QTextEdit {
                background: #0b0d12;
                border: 1px solid #2a2f3a;
                border-radius: 12px;
                padding: 10px;
                color: #d6d9e3;
            }
        """)

        self.sim = SimSource()
        self.alive = 0

        # ---- Keyboard state
        self.keys_down: set[int] = set()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # 키 입력 받기
        self.setFocus()

        # ---- Gauges
        self.g_speed = DialGauge("SPEED", "km/h", 0, 200)
        self.g_rpm = DialGauge("RPM", "x100", 0, 80)  # RPM/100

        # ---- Center status (Gear + small metrics)
        self.lbl_gear = QLabel("P")
        self.lbl_gear.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_gear.setStyleSheet("font-size: 56px; font-weight: 800; letter-spacing: 2px;")

        self.lbl_batt = QLabel("--.- V")
        self.lbl_temp = QLabel("-- °C")
        self.lbl_steer = QLabel("--.- °")
        self.lbl_pedals = QLabel("THR --% | BRK --%")
        for lb in (self.lbl_batt, self.lbl_temp, self.lbl_steer, self.lbl_pedals):
            lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lb.setStyleSheet("font-size: 14px; color: #aab0bd;")

        center_box = QGroupBox("STATUS")
        center_layout = QVBoxLayout()
        center_layout.addStretch(1)
        center_layout.addWidget(self.lbl_gear)
        center_layout.addSpacing(6)

        row_small = QHBoxLayout()
        row_small.addWidget(self._pill("BAT", self.lbl_batt))
        row_small.addWidget(self._pill("TEMP", self.lbl_temp))
        row_small.addWidget(self._pill("STEER", self.lbl_steer))
        center_layout.addLayout(row_small)

        center_layout.addSpacing(8)
        center_layout.addWidget(self.lbl_pedals)
        center_layout.addStretch(1)
        center_box.setLayout(center_layout)

        # ---- Lamps (warnings)
        self.lamp_overtemp = self._lamp("OVER TEMP")
        self.lamp_underv = self._lamp("UNDER VOLT")
        self.lamp_comm = self._lamp("COMM LOSS")

        # ---- Indicators (icons)
        self.ind_left = self._indicator("◀")
        self.ind_right = self._indicator("▶")
        self.ind_door = self._indicator("DOOR")
        self.ind_lane = self._indicator("LANE")
        self.ind_coll = self._indicator("COLL")

        warn_box = QGroupBox("WARNINGS / INDICATORS")
        warn_layout = QVBoxLayout()
        warn_row = QHBoxLayout()
        warn_row.addWidget(self.lamp_overtemp)
        warn_row.addWidget(self.lamp_underv)
        warn_row.addWidget(self.lamp_comm)
        ind_row = QHBoxLayout()
        ind_row.addWidget(self.ind_left)
        ind_row.addWidget(self.ind_right)
        ind_row.addWidget(self.ind_door)
        ind_row.addWidget(self.ind_lane)
        ind_row.addWidget(self.ind_coll)
        warn_layout.addLayout(warn_row)
        warn_layout.addSpacing(6)
        warn_layout.addLayout(ind_row)
        warn_box.setLayout(warn_layout)

        # ---- Manual events (still useful)
        ctrl_box = QGroupBox("MANUAL EVENTS / SHORTCUTS")
        ctrl_layout = QVBoxLayout()

        # Gear buttons
        gear_row = QHBoxLayout()
        btn_p = QPushButton("P (1)")
        btn_r = QPushButton("R (2)")
        btn_n = QPushButton("N (3)")
        btn_d = QPushButton("D (4)")
        btn_p.clicked.connect(lambda: self._set_gear(0))
        btn_r.clicked.connect(lambda: self._set_gear(1))
        btn_n.clicked.connect(lambda: self._set_gear(2))
        btn_d.clicked.connect(lambda: self._set_gear(3))
        gear_row.addWidget(btn_p); gear_row.addWidget(btn_r); gear_row.addWidget(btn_n); gear_row.addWidget(btn_d)
        ctrl_layout.addLayout(gear_row)

        # hints
        hint = QLabel("Keys: ↑ accel, ↓ brake, ←/→ steer, SPACE reset\n"
                      "1/2/3/4 = P/R/N/D, A/D = blinkers, O = door")
        hint.setStyleSheet("color:#aab0bd; font-size:12px;")
        ctrl_layout.addWidget(hint)

        btn_lane_l = QPushButton("Lane Departure Left")
        btn_lane_r = QPushButton("Lane Departure Right")
        btn_lane_c = QPushButton("Clear Lane")
        btn_coll = QPushButton("Collision!")
        btn_coll_c = QPushButton("Clear Collision")

        btn_lane_l.clicked.connect(self.sim.trigger_lane_left)
        btn_lane_r.clicked.connect(self.sim.trigger_lane_right)
        btn_lane_c.clicked.connect(self.sim.clear_lane)
        btn_coll.clicked.connect(self.sim.trigger_collision)
        btn_coll_c.clicked.connect(self.sim.clear_collision)

        ctrl_layout.addWidget(btn_lane_l)
        ctrl_layout.addWidget(btn_lane_r)
        ctrl_layout.addWidget(btn_lane_c)
        ctrl_layout.addWidget(btn_coll)
        ctrl_layout.addWidget(btn_coll_c)
        ctrl_layout.addStretch(1)
        ctrl_box.setLayout(ctrl_layout)

        # ---- Event log
        self.log = QTextEdit()
        self.log.setReadOnly(True)

        # ---- Main layout
        top_row = QHBoxLayout()
        top_row.addWidget(self._card_wrap(self.g_speed, "LEFT GAUGE"), 2)
        top_row.addWidget(center_box, 2)
        top_row.addWidget(self._card_wrap(self.g_rpm, "RIGHT GAUGE"), 2)

        mid_row = QHBoxLayout()
        mid_row.addWidget(warn_box, 3)
        mid_row.addWidget(ctrl_box, 2)

        main = QVBoxLayout()
        main.addLayout(top_row, 3)
        main.addLayout(mid_row, 2)
        main.addWidget(QLabel("EVENT LOG"))
        main.addWidget(self.log, 2)
        self.setLayout(main)

        # ---- Diagnostics
        self._comm_loss_enabled = False  # real CAN 붙이면 True로
        self.last_rx_pt1 = time.time()

        # ---- Edge log flags
        self._coll_logged = False
        self._lane_logged = False
        self._door_logged = False

        # ---- Timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(50)  # 20 Hz

    # ================= Keyboard control =================
    def keyPressEvent(self, event):
        k = event.key()
        self.keys_down.add(k)

        # one-shot keys
        if k == Qt.Key.Key_1: self._set_gear(0)
        elif k == Qt.Key.Key_2: self._set_gear(1)
        elif k == Qt.Key.Key_3: self._set_gear(2)
        elif k == Qt.Key.Key_4: self._set_gear(3)

        elif k == Qt.Key.Key_A: self.sim.toggle_left()
        elif k == Qt.Key.Key_D: self.sim.toggle_right()
        elif k == Qt.Key.Key_O: self.sim.toggle_door()

        elif k == Qt.Key.Key_Space:
            # 페달/조향 리셋
            if hasattr(self.sim, "release_pedals"):
                self.sim.release_pedals()
            if hasattr(self.sim, "set_steer"):
                self.sim.set_steer(0.0)
            # 속도도 멈추고 싶으면(선택): P로
            # self._set_gear(0)

        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        k = event.key()
        if k in self.keys_down:
            self.keys_down.remove(k)
        super().keyReleaseEvent(event)

    def _apply_keyboard_controls(self, dt: float):
        """
        Continuous control while keys are held.
        Requires SimSource v2 functions: set_throttle, set_brake, set_steer.
        """
        # steer: hold left/right
        steer_step = 70.0 * dt  # deg per sec feel
        if Qt.Key.Key_Left in self.keys_down:
            self.sim.set_steer(getattr(self.sim, "steer", 0.0) - steer_step)
        elif Qt.Key.Key_Right in self.keys_down:
            self.sim.set_steer(getattr(self.sim, "steer", 0.0) + steer_step)
        else:
            # 자연스럽게 중앙으로 복귀(soft)
            cur = getattr(self.sim, "steer", 0.0)
            if abs(cur) < 0.5:
                self.sim.set_steer(0.0)
            else:
                self.sim.set_steer(cur * (1.0 - 3.5 * dt))

        # throttle / brake: hold up/down
        thr_step = 1.4 * dt
        brk_step = 1.8 * dt

        # SimSource v2: throttle/brake_pedal are in 0..1
        if hasattr(self.sim, "set_throttle") and hasattr(self.sim, "set_brake"):
            thr = float(getattr(self.sim, "throttle", 0.0))
            brk = float(getattr(self.sim, "brake_pedal", 0.0))

            if Qt.Key.Key_Up in self.keys_down:
                thr = min(1.0, thr + thr_step)
            if Qt.Key.Key_Down in self.keys_down:
                brk = min(1.0, brk + brk_step)

            # if neither pressed, 자연 감소(스프링)
            if Qt.Key.Key_Up not in self.keys_down:
                thr = max(0.0, thr - 1.2 * dt)
            if Qt.Key.Key_Down not in self.keys_down:
                brk = max(0.0, brk - 2.0 * dt)

            self.sim.set_throttle(thr)
            self.sim.set_brake(brk)

    def _set_gear(self, g: int):
        if hasattr(self.sim, "set_gear"):
            self.sim.set_gear(g)
            self._log_event(f"Gear set: {gear_text(g)}")

    # ================= UI helpers =================
    def _card_wrap(self, widget: QWidget, title: str) -> QGroupBox:
        box = QGroupBox(title)
        lay = QVBoxLayout()
        lay.addWidget(widget)
        box.setLayout(lay)
        return box

    def _pill(self, name: str, value_label: QLabel) -> QFrame:
        fr = QFrame()
        fr.setStyleSheet("""
            QFrame {
                background: #0b0d12;
                border: 1px solid #2a2f3a;
                border-radius: 12px;
                padding: 10px;
            }
        """)
        fr.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        n = QLabel(name)
        n.setAlignment(Qt.AlignmentFlag.AlignCenter)
        n.setStyleSheet("font-size: 11px; color: #6f7787;")

        v = value_label
        v.setStyleSheet("font-size: 16px; color: #e6e8ee; font-weight: 600;")

        lay = QVBoxLayout()
        lay.addWidget(n)
        lay.addWidget(v)
        fr.setLayout(lay)
        return fr

    def _lamp(self, text: str) -> QLabel:
        lb = QLabel(text)
        lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lb.setStyleSheet("padding:10px; border-radius:10px; background:#1b2030; border:1px solid #2a2f3a; color:#aab0bd;")
        return lb

    def _indicator(self, text: str) -> QLabel:
        lb = QLabel(text)
        lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lb.setStyleSheet("padding:10px; border-radius:10px; background:#0b0d12; border:1px solid #2a2f3a; color:#aab0bd; font-size:16px;")
        return lb

    def _set_lamp_on(self, lb: QLabel, on: bool):
        if on:
            lb.setStyleSheet("padding:10px; border-radius:10px; background:#e23b3b; border:1px solid #ff6b6b; color:white; font-weight:700;")
        else:
            lb.setStyleSheet("padding:10px; border-radius:10px; background:#1b2030; border:1px solid #2a2f3a; color:#aab0bd;")

    def _set_indicator_on(self, lb: QLabel, on: bool, bg: str, fg: str = "#0b0d12"):
        if on:
            lb.setStyleSheet(f"padding:10px; border-radius:10px; background:{bg}; border:1px solid {bg}; color:{fg}; font-weight:800; font-size:16px;")
        else:
            lb.setStyleSheet("padding:10px; border-radius:10px; background:#0b0d12; border:1px solid #2a2f3a; color:#aab0bd; font-size:16px;")

    def _log_event(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self.log.append(f"[{ts}] {msg}")

    # ================= main loop =================
    def tick(self):
        # dt for keyboard control
        now = time.time()
        if not hasattr(self, "_last_tick"):
            self._last_tick = now
        dt = max(0.001, min(0.2, now - self._last_tick))
        self._last_tick = now

        # continuous keyboard control
        self._apply_keyboard_controls(dt)

        # read sim
        st = self.sim.read()
        self.alive = (self.alive + 1) & 0xFF

        # Pack frames (spec-verified)
        f100 = spec.pack_0x100(st.speed_kph, st.rpm, st.gear, self.alive)
        f101 = spec.pack_0x101(st.steer_deg, self.alive)
        f110 = spec.pack_0x110(st.coolant_c, st.batt_v, self.alive)
        f120 = spec.pack_0x120(st.left, st.right, st.door_open, self.alive)
        f130 = spec.pack_0x130(st.lane_left, st.lane_right, st.collision, self.alive)

        # Unpack (acts like "received")
        u100 = spec.unpack_0x100(f100.data)
        u101 = spec.unpack_0x101(f101.data)
        u110 = spec.unpack_0x110(f110.data)
        u120 = spec.unpack_0x120(f120.data)
        u130 = spec.unpack_0x130(f130.data)

        # Update gauges
        self.g_speed.setValue(u100["speed_kph"])
        self.g_rpm.setValue(u100["rpm"] / 100.0)

        # Center status
        self.lbl_gear.setText(gear_text(u100["gear"]))
        self.lbl_batt.setText(f"{u110['batt_v']:.2f} V")
        self.lbl_temp.setText(f"{u110['coolant_c']} °C")
        self.lbl_steer.setText(f"{u101['steer_deg']:.1f} °")

        thr = float(getattr(self.sim, "throttle", 0.0))
        brk = float(getattr(self.sim, "brake_pedal", 0.0))
        self.lbl_pedals.setText(f"THR {thr*100:>3.0f}% | BRK {brk*100:>3.0f}%")

        # Indicators (blinkers blink)
        blink_phase = (int(time.time() * 2) % 2) == 0  # 1Hz on/off
        left_on = u120["left"] and blink_phase
        right_on = u120["right"] and blink_phase

        self._set_indicator_on(self.ind_left, left_on, bg="#ffd34d")
        self._set_indicator_on(self.ind_right, right_on, bg="#ffd34d")
        self._set_indicator_on(self.ind_door, u120["door_open"], bg="#59b8ff")
        self._set_indicator_on(self.ind_lane, (u130["lane_left"] or u130["lane_right"]), bg="#ff7aa2")
        self._set_indicator_on(self.ind_coll, u130["collision"], bg="#ff5a5a", fg="white")

        # Diagnostics
        over_temp = u110["coolant_c"] >= 105
        under_v = u110["batt_v"] <= 11.50
        comm_loss = False
        if self._comm_loss_enabled:
            comm_loss = (time.time() - self.last_rx_pt1) > 0.2

        self._set_lamp_on(self.lamp_overtemp, over_temp)
        self._set_lamp_on(self.lamp_underv, under_v)
        self._set_lamp_on(self.lamp_comm, comm_loss)

        # Edge-triggered logging
        if u130["collision"]:
            if not self._coll_logged:
                self._coll_logged = True
                self._log_event("⚠ Collision detected")
        else:
            self._coll_logged = False

        if u130["lane_left"] or u130["lane_right"]:
            if not self._lane_logged:
                self._lane_logged = True
                side = "LEFT" if u130["lane_left"] else "RIGHT"
                self._log_event(f"⚠ Lane departure: {side}")
        else:
            self._lane_logged = False

        if u120["door_open"]:
            if not self._door_logged:
                self._door_logged = True
                self._log_event("Door opened")
        else:
            self._door_logged = False


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Dashboard()
    w.resize(1100, 720)
    w.show()
    sys.exit(app.exec())
