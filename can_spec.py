from __future__ import annotations
from dataclasses import dataclass
import struct
from typing import Dict, Any

# Standard CAN 11-bit IDs
ID_VEH_PT_1   = 0x100  # speed/rpm/gear
ID_VEH_PT_2   = 0x101  # steering
ID_VEH_ENV_1  = 0x110  # coolant/batt
ID_VEH_BODY_1 = 0x120  # blinker/door
ID_ADAS_EVT   = 0x130  # lane/collision

# Bitfields (BODY)
BIT_LEFT_BLINKER  = 1 << 6
BIT_RIGHT_BLINKER = 1 << 7
BIT_DOOR_OPEN     = 1 << 0  # DoorFL as "door open" 대표

# Bitfields (ADAS)
BIT_LANE_LEFT   = 1 << 0
BIT_LANE_RIGHT  = 1 << 1
BIT_COLLISION   = 1 << 2

def xor_checksum(b: bytes) -> int:
    x = 0
    for v in b:
        x ^= v
    return x & 0xFF

@dataclass
class CanFrame:
    can_id: int
    data: bytes  # length 8

def pack_0x100(speed_kph: float, rpm: int, gear: int, alive: int) -> CanFrame:
    # speed raw: 0.1 kph
    speed_raw = int(max(0, min(2500, round(speed_kph * 10))))
    rpm_raw = int(max(0, min(8000, rpm)))
    gear_raw = int(max(0, min(4, gear)))
    b0_5 = struct.pack("<HHBB", speed_raw, rpm_raw, gear_raw, alive & 0xFF)  # 6 bytes
    csum = xor_checksum(b0_5)
    data = b0_5 + bytes([csum, 0])
    return CanFrame(ID_VEH_PT_1, data)

def unpack_0x100(data: bytes) -> Dict[str, Any]:
    speed_raw, rpm_raw, gear_raw, alive = struct.unpack("<HHBB", data[:6])
    return {
        "speed_kph": speed_raw / 10.0,
        "rpm": rpm_raw,
        "gear": gear_raw,
        "alive": alive,
        "checksum_ok": (data[6] == xor_checksum(data[:6])),
    }

def pack_0x101(steer_deg: float, alive: int) -> CanFrame:
    # steering raw: 0.1 deg, int16
    steer_raw = int(max(-4500, min(4500, round(steer_deg * 10))))
    # Throttle/Brake/YawRate는 이번 MVP에서 0으로 둠(확장 가능)
    throttle = 0
    brake = 0
    yaw = 0
    b0_5 = struct.pack("<hBBbB", steer_raw, throttle, brake, yaw, alive & 0xFF)  # 6 bytes
    csum = xor_checksum(b0_5)
    data = b0_5 + bytes([csum, 0])
    return CanFrame(ID_VEH_PT_2, data)

def unpack_0x101(data: bytes) -> Dict[str, Any]:
    steer_raw, throttle, brake, yaw, alive = struct.unpack("<hBBbB", data[:6])
    return {
        "steer_deg": steer_raw / 10.0,
        "alive": alive,
        "checksum_ok": (data[6] == xor_checksum(data[:6])),
    }

def pack_0x110(coolant_c: int, batt_v: float, alive: int) -> CanFrame:
    coolant = int(max(-40, min(125, coolant_c)))
    batt_raw = int(max(0, min(2000, round(batt_v * 100))))  # 0.01V
    ambient = 20  # MVP 고정
    soc = 160     # 80.0% (0.5% step)
    b0_5 = struct.pack("<bbHB B", coolant, ambient, batt_raw, soc & 0xFF, alive & 0xFF)  # 6 bytes
    csum = xor_checksum(b0_5)
    data = b0_5 + bytes([csum, 0])
    return CanFrame(ID_VEH_ENV_1, data)

def unpack_0x110(data: bytes) -> Dict[str, Any]:
    coolant, ambient, batt_raw, soc, alive = struct.unpack("<bbHB B", data[:6])
    return {
        "coolant_c": int(coolant),
        "batt_v": batt_raw / 100.0,
        "alive": alive,
        "checksum_ok": (data[6] == xor_checksum(data[:6])),
    }

def pack_0x120(left: bool, right: bool, door_open: bool, alive: int) -> CanFrame:
    door_bits = 0
    body_bits = 0
    if door_open:
        door_bits |= BIT_DOOR_OPEN
    if left:
        body_bits |= BIT_LEFT_BLINKER
    if right:
        body_bits |= BIT_RIGHT_BLINKER
    turn_sound = 1 if (left or right) else 0
    b0_5 = bytes([door_bits, body_bits, turn_sound, 0, 0, alive & 0xFF])
    csum = xor_checksum(b0_5)
    data = b0_5 + bytes([csum, 0])
    return CanFrame(ID_VEH_BODY_1, data)

def unpack_0x120(data: bytes) -> Dict[str, Any]:
    door_bits, body_bits, turn_sound, _, _, alive = data[:6]
    return {
        "door_open": bool(door_bits & BIT_DOOR_OPEN),
        "left": bool(body_bits & BIT_LEFT_BLINKER),
        "right": bool(body_bits & BIT_RIGHT_BLINKER),
        "alive": alive,
        "checksum_ok": (data[6] == xor_checksum(data[:6])),
    }

def pack_0x130(lane_left: bool, lane_right: bool, collision: bool, alive: int) -> CanFrame:
    ev = 0
    if lane_left: ev |= BIT_LANE_LEFT
    if lane_right: ev |= BIT_LANE_RIGHT
    if collision: ev |= BIT_COLLISION
    severity = 2 if collision else (1 if (lane_left or lane_right) else 0)
    ttc_raw = 250 if collision else 0  # 2.50s (0.01s)
    b0_5 = struct.pack("<BBHB B", ev & 0xFF, severity & 0xFF, ttc_raw, alive & 0xFF, 0)  # 6 bytes
    csum = xor_checksum(b0_5)
    data = b0_5 + bytes([csum, 0])
    return CanFrame(ID_ADAS_EVT, data)

def unpack_0x130(data: bytes) -> Dict[str, Any]:
    ev, severity, ttc_raw, alive, _ = struct.unpack("<BBHB B", data[:6])
    return {
        "lane_left": bool(ev & BIT_LANE_LEFT),
        "lane_right": bool(ev & BIT_LANE_RIGHT),
        "collision": bool(ev & BIT_COLLISION),
        "severity": severity,
        "ttc_s": ttc_raw / 100.0,
        "alive": alive,
        "checksum_ok": (data[6] == xor_checksum(data[:6])),
    }
