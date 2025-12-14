# CAN-based Virtual ECU & Vehicle Cluster Simulator (1) UI
#  CAN 기반 가상 ECU & 차량 계기판 시뮬레이터 (1) UI

---
📎 Blog : https://sugadream03.tistory.com/33

📎 DATE : 2025.12.14

##  Overview 

> This project implements a **CAN-based virtual vehicle system** that simulates driver inputs, vehicle dynamics, ECU logic, and a digital instrument cluster (HMI).  
It is designed to understand **automotive embedded system architecture** without requiring a real vehicle or large-scale hardware.

본 프로젝트는 **운전자 입력 기반 차량 동역학 시뮬레이터**와 **CAN 통신 기반 디지털 계기판(HMI)** 을 구현한 가상 전장 시스템이다.  

실제 차량이나 대형 설비 없이도  
자동차 전장 시스템의 구조를 이해하고 검증하는 것을 목표로 한다.


<p align="center">
  <img src="images\image.png" width="900">
</p>


---

##  Motivation 
  
>Modern automotive and industrial systems consist of **multiple ECUs communicating over networks**.  
However, real vehicle testing is costly, risky, and difficult to repeat.
> Simulation-based development (SIL/MIL/HIL) is therefore a **mandatory step** in industry.


현대 자동차·산업 시스템은  **여러 ECU가 통신하며 동작하는 구조**를 가진다.  

하지만 실차 테스트는  
- 비용이 매우 높고  
- 안전 리스크가 있으며  
- 반복 테스트가 어렵다  

그래서 산업 현장에서는 
**시뮬레이션 기반 개발(SIL/MIL/HIL)** 이 필수적으로 사용된다.

본 프로젝트는 이러한 산업적 흐름을 반영하여  
**SIL(Software-in-the-Loop) 관점에서 전장 시스템을 재현**한다.

---

##  System Architecture 

```

[Keyboard Input]
↓
[Vehicle Dynamics Simulator]
↓
[CAN Message Pack]
↓
[CAN Message Unpack]
↓
[Digital Instrument Cluster (HMI)]

```

- All displayed values are derived **only from CAN-unpacked data**
- Layered design identical to real ECU communication flow

---

##  CAN Message Specification

| CAN ID | Description |
|------|------------|
| 0x100 | Speed / RPM / Gear |
| 0x101 | Steering Angle |
| 0x110 | Coolant Temperature / Battery Voltage |
| 0x120 | Turn Signals / Door Status |
| 0x130 | ADAS Events (Lane Departure / Collision) |

---

##  Key Features | 주요 기능

###  1. Driver Input Simulation
```
- Keyboard-based control  
  - ↑ / ↓ : Acceleration / Brake  
  - ← / → : Steering  
  - 1 / 2 / 3 / 4 : P / R / N / D  
- Throttle / Brake pedal abstraction
```
- Drive(Acceleration / Brake)
<p align="center">
  <img src="images\drive.gif" width="900">
</p>
- control



<p align="center">
  <img src="images\g.gif" width="900">
</p>


---

###  2. Vehicle Dynamics Model 
```
- Time-based update (`dt`) independent of frame rate
- Simple longitudinal dynamics
- RPM, coolant temperature, battery voltage linked to vehicle state
```
<p align="center">
  <img src="images\env.gif" width="900">
</p>

---

### 3. CAN-based ECU Logic
```
- Custom CAN message design
- Modular Pack / Unpack structure
- Hardware-independent architecture (ready for ESP32 + MCP2515)
```
<p align="center">
  <img src="images\can.gif" width="900">
</p>

---

### 4. Digital Cluster (HMI)
- Automotive-style dark theme UI
- Speedometer & RPM gauge
- Warning lamps & indicators
- Event log (collision, lane departure, door open)

---

## 5.  Tech Stack

- **Language**: Python 3
- **GUI**: PyQt6
- **Architecture**: SIL (Software-in-the-Loop)
- **Protocol**: Custom CAN message specification

---

## Why Simulation? 

>Simulation enables early verification, cost reduction, and repeatable testing  
before hardware availability.

시뮬레이션은 단순한 대체 수단이 아니라  
**개발 초기 검증을 위한 필수 단계**다.

본 프로젝트는  
- 실제 하드웨어 없이 시스템 구조를 먼저 검증하고  
- 이후 실제 ECU(HIL)로 확장 가능한 구조  

로 구성했다. 



---

##  Applicable Roles 
This project is applicable to:

- **Embedded Software Engineer**
- **Automotive Software Engineer**
- **Quality / Test Engineer**
- **Production / Manufacturing Engineer**

> Focused on system-level understanding, timing, communication, and verification.

---

##  Future Work

- ESP32 + MCP2515 real CAN communication
- Hardware-in-the-Loop (HIL) testing
- Fault injection & diagnostic scenarios
- Communication error handling (Alive counter, timeout)

