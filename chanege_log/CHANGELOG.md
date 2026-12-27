# 🥕 구형 CAN(니로 EV) 감속 지연 & 정차 크립 패치 버전별 정리 (순정 → v1 → v2 → v3 → v4 → v5 → v6 → v7 → v8 → v9 → v10 → v11 → v12)

> **차량 및 설정**
> - **차량**: 기아 니로 EV 2022 (구형 CAN, Camera SCC 배선 개조, openpilot 롱컨)
> - **고정 설정**: **`VEgoStopping = 10` 고정** (상향 시 정체 구간 승차감 저하), `StoppingAccel = -50` (`-0.50 m/s²`)
> - **수정 파일 (방법 B)**: `/data/openpilot/opendbc_repo/opendbc/car/hyundai/creep_fix.py` (`v12a / v12b / v11` 통합 모듈) + `carcontroller.py` (불변 3줄 최소 훅)

---

## 🚦 1. 속도 구간별 버전 진화 과정 (한눈에 보기: 순정 → v12)

감속 시작(`60 km/h`)부터 완전 정지(`0 km/h`)까지 각 버전에서 차량이 실제로 어떻게 움직였는지 비교한 표입니다.

| 속도 구간 | 순정 | v1~v2 | v3 (칼정차) | v5~v10 | v11 (보존) | **🏆 v12 (최종 완성본)** |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **중·고속**<br>`60 → 18 km/h` | ❌ **2~5초간 밀림**<br>(`ComfortBand=0.7`) | ✅ **v2부터 즉시 개입**<br>(전 속도 `Band=0`) | ✅ **즉시 개입**<br>(전 속도 `Band=0`) | ✅ **즉시 개입**<br>(전 속도 `Band=0`) | ✅ **즉시 개입**<br>(전 속도 `Band=0`) | 🏆 **즉시 개입 유지**<br>(전 속도 `Band=0.0` 보존) |
| **중·저속**<br>`18 → 6 km/h` | ❌ **뒤늦게 급꺾임**<br>(밀린 만큼 급감속) | ✅ **매끈한 단일 곡선**<br>(목표 1:1 추종) | ✅ **매끈한 단일 곡선**<br>(목표 1:1 추종) | ✅ **매끈한 단일 곡선**<br>(목표 1:1 추종) | ✅ **매끈한 단일 곡선**<br>(목표 1:1 추종) | 🏆 **매끈한 단일 곡선**<br>(목표 1:1 추종 + `DCEnable` 지연 0) |
| **저속 크립 구간**<br>`6 → 1.0 km/h` | ❌ **3~4초 기어감**<br>(브레이크 미작동) | ⚠️ **v2: 서지만 떨림**<br>(경계 진동 37회) | ✅ **무진동 통과**<br>(크립 없이 즉시 감속) | ⚠️ **v10: `3→2km/h` 충격**<br>(회생종료 시 유압 재클램프) | ⚠️ **14/19건 풀림·출렁임**<br>(`3.3→2.2km/h`, 과보정 18/19건) | 🏆 **전환 연속화 + 과보정 완화**<br>(선제 블렌드 + `-0.15` 안착 + 7점 `jU`/`jL`) |
| **정차·재출발 끝단**<br>`1.0 → 0 km/h` | ❌ **막판에 '턱' 멈춤**<br>(기어가다 급정지) | ⚠️ **v2: 풀려 재밀림**<br>(`0.4→0.8 km/h`) | ✅ **재밀림 0회 칼정차**<br>(ESC 클램프 충격 남음) | ✅ **v10: 8/11 무반동**<br>(3/11 조기 `StandStill`) | ⚠️ **정지충격 0 (중앙 `0.21°/s`)**<br>(재출발 `SR` 오점등 3건 · `a_boost` 동결 8/19건) | 🏆 **`v11` 무충격 정차 + 버그 수정**<br>(재출발 오점등 `0건` · `a_boost` 동결 해제) |

---

---

## 📦 [순정] 패치 전 상태

### 🎯 어떤 상태였나?
- 구형 CAN 차량에만 `SCC14`의 **`ComfortBand` (허용 오차 데드밴드)**가 `0.6 ~ 1.2 m/s²`로 넓게 들어가 있던 상태.
- 차량 브레이크 모듈(ESC)이 *"오차가 허용 범위 안이니 유압 브레이크(`DCEnable`)를 안 잡겠다"*고 판단해 모든 문제가 시작됨.

### 💻 순정 코드 (`carcontroller.py`)
```python
# [위치 2] HyundaiJerk.make_jerk() 내부
self.cb_upper = np.clip(0.9 + accel * 0.2, 0, 1.2)  # 항상 0.6 ~ 0.9로 열려 있음
self.cb_lower = np.clip(0.8 + accel * 0.2, 0, 1.2)
```

---

---

## 🧪 [v1] 저속 구간만 `ComfortBand = 0` 패치

### 🎯 무엇을 바꿨나?
- **"저속에서만 기어가니까 저속(`7.2 km/h` 이하)에서만 데드밴드를 0으로 줄이자!"**
- `7.2 km/h` 이하는 `ComfortBand = 0`, `18 km/h` 이상은 순정 그대로 유지하도록 속도별 비율(`cb_scale`)만 곱해줌.

### 💻 v1 코드 (`순정 → v1` 변경점)
```python
# [위치 1] 크립 토크 보정 없음 (순정 그대로)

# [위치 2] HyundaiJerk.make_jerk() 내부
cb_scale = float(np.interp(CS.out.vEgo, [2.0, 5.0], [0.0, 1.0]))  # 7.2km/h 이하만 0
self.cb_upper = float(np.clip(0.9 + accel * 0.2, 0, 1.2)) * cb_scale
self.cb_lower = float(np.clip(0.8 + accel * 0.2, 0, 1.2)) * cb_scale
```

### 📈 v1 주행 로그(`000002e9`) 결과
- **좋아진 점 (수치)**: `7.2 km/h` 이하에서 유압 브레이크 스위치(`DCEnable = 1`)가 켜지는 비율이 **11.7% → 85% 이상**으로 상승함.
- **남은 문제 (체감이 안 된 이유 2가지)**:
  1. **초반 밀림 그대로**: 감속은 보통 `40~60 km/h`에서 시작하는데, `18 km/h` 이상에서는 데드밴드가 그대로 살아 있어서 **감속 초반 3~5초 동안 브레이크가 안 걸리고 밀리다가 급하게 꺾이는 현상**이 똑같았음.
  2. **모터 크립 토크에 밀림**: `6 km/h` 이하에서 브레이크 스위치(`DCEnable = 1`)는 켜졌지만, 니로 EV 모터가 앞으로 밀어내는 **크립 토크(`+0.35 ~ +0.40 m/s²`)**가 플래너의 약한 감속 요청(`-0.35 m/s²`)을 이겨버려 여전히 3~4초간 기어감.

---

---

## 🔧 [v2] 전 속도 `ComfortBand = 0` + 저속 모터 크립 상쇄 패치

### 🎯 무엇을 바꿨나? (`v1 → v2` 핵심 변경 2가지)
1. **초반 밀림 해결**: `7.2 km/h` 이하만 줄이던 것을 버리고, 신형 CAN-FD 차량처럼 **모든 속도에서 `ComfortBand = 0.0`**으로 고정.
2. **막판 기어가기 해결**: `6.5 km/h (1.8 m/s)` 이하에서 감속할 때, 니로 EV 모터가 앞으로 미는 힘(`+0.35 ~ +0.40 m/s²`)만큼 **브레이크를 `-0.35 ~ -0.40 m/s²` 더 밟아주는 `creep_comp` 보정**을 새로 추가.

### 💻 v2 코드 (`v1 → v2` 변경점)
```python
# [위치 1] 6.5km/h(1.8m/s) 이하 감속 시 모터 크립 토크 상쇄 추가 (신규)
casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
if self.CP.openpilotLongitudinalControl and actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and accel < -0.1 and actuators.aTarget < -0.05:
  creep_comp = float(np.interp(CS.out.vEgo, [0.3, 1.2, 1.8], [-0.40, -0.35, 0.0]))
  fade_by_target = float(np.interp(actuators.aTarget, [-0.20, -0.05], [1.0, 0.0]))
  accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))

# [위치 2] HyundaiJerk.make_jerk() 내부: 전 속도 0.0으로 변경
self.cb_upper = 0.0
self.cb_lower = 0.0
```

### 📈 v2 주행 로그(`20261018`) 결과
- **확실히 해결된 점**:
  - **중·고속 감속 지연 완전 해결**: `60 km/h`에서 감속 시작 즉시 브레이크가 잡히며 `60 → 5 km/h`까지 매끈한 곡선으로 감속됨.
  - **일반 정차 시간 반토막**: `정차 2`, `정차 3` 로그에서 `5 → 0 km/h` 정차 시간이 **`2.0 ~ 2.3초`**로 줄어들며 기어가는 현상이 사라짐.
  - **정체 구간(`정체 15, 16, 17`) 합격**: `2~3 km/h`까지 줄였다가 다시 출발할 때 울컥거림 없이 부드럽게 재가속됨.
- **새로 발견된 2가지 미세 버그 (`정차 1`, `정체 16`)**:
  1. **브레이크 떨림(채터링)**: 코드에 넣은 `and accel < -0.1` 조건 때문에, 브레이크가 잘 들어서 차속이 순간 목표보다 살짝 낮아지면 PID가 `accel`을 `-0.09`로 올림 → 그 순간 보정(`-0.40`)이 갑자기 꺼졌다 켜졌다 하면서 **0.2초마다 브레이크가 `-0.50 ↔ -0.09`로 최대 37번 진동**함.
  2. **멈추기 직전(`0.4 km/h`) 잠깐 풀림**: `0.5 km/h` 이하가 되어 `pid`에서 `stopping`(`StopReq=1`)으로 넘어가는 순간, `creep_comp`는 꺼지는데 순정 `stopping`은 보정 전 약한 값(`-0.07 ~ -0.27`)부터 다시 시작해서 **다 멈췄던 차가 `0.4 → 0.8 km/h`로 잠깐 다시 앞으로 밀렸다가 멈춤**.

---

---

## 🏆 [v3] 무진동 연속 크립 상쇄 + `stopping` 즉시 홀드 (칼정차 검증 완료)

### 🎯 무엇을 바꿨나? (`v2 → v3` 핵심 수정 2가지)
1. **브레이크 떨림(채터링) 제거**: 문제를 일으킨 **`and accel < -0.1` 조건을 삭제**하고, 플래너의 목표 감속도(`aTarget`)에만 비례해서 보정이 부드럽게 들어가도록 수정 (`aReq` 점프 **37회 → 0회**).
2. **정차 직전 재밀림 차단**: **`if stopping: accel = float(min(accel, -0.50))` 두 줄을 추가**하여, `pid`에서 `stopping`으로 넘어가는 바로 그 순간 브레이크가 풀리지 않고 즉시 `-0.50 m/s²`로 꽉 잡아주도록 수정.

### 💻 v3 코드 (`v2 → v3` 정확한 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
-      if self.CP.openpilotLongitudinalControl and actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and accel < -0.1 and actuators.aTarget < -0.05:
-        creep_comp = float(np.interp(CS.out.vEgo, [0.3, 1.2, 1.8], [-0.40, -0.35, 0.0]))
-        fade_by_target = float(np.interp(actuators.aTarget, [-0.20, -0.05], [1.0, 0.0]))
-        accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
+      if self.CP.openpilotLongitudinalControl:
+        if stopping:
+          accel = float(min(accel, -0.50))  # [수정 2] stopping 진입 즉시 브레이크 풀림 방지(-0.50 유지)
+        elif actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and actuators.aTarget < -0.05:  # [수정 1] accel < -0.1 절벽 조건 삭제!
+          creep_comp = float(np.interp(CS.out.vEgo, [0.3, 1.2, 1.8], [-0.40, -0.35, 0.0]))
+          fade_by_target = float(np.interp(actuators.aTarget, [-0.25, -0.05], [1.0, 0.0]))
+          accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```
*(위치 2의 `self.cb_upper = 0.0`, `self.cb_lower = 0.0`은 v2와 동일하게 유지)*

### 📈 v3 주행 로그(`20261019`) 결과
- **저속 브레이크 떨림(`aReq` 점프)**: v2에서 최대 37회 발생하던 점프가 3개 로그 모두 **0회**로 완벽히 제거됨.
- **정차 직전 재밀림**: **0회** (`5.0 → 0.3 km/h`까지 단 2.0초 만에 단조 감속).
- **미세 개선 포인트(→ v4 설계 이유)**: `0.9 km/h`에서 `StopReq = 1`이 켜질 때 니로 EV의 ESC가 자체적으로 `-0.20 m/s²`를 추가하는데, 여기에 `aReq = -0.50`을 동시에 넣다 보니 실제 ESC 제동 목표(`accRef`)가 **`-0.73 m/s²`로 급증**하여 마지막 바퀴 잠김 순간(`0.9 → 0.0 km/h`)에 살짝 멈추는 체감이 남음.

---

---

## 🛋️ [v4] 리무진 소프트 정차 (바퀴 잠김 직전 `0.9→0 km/h` 압력 페더링)

### 🎯 무엇을 바꿨나? (`v3 → v4` 마지막 정차 질감 튜닝)
1. **크립 재발 원천 차단 (`6.5 → 1.0 km/h` 구간 유지)**: 기어가는 현상을 막아주는 `pid` 감속 구간과 `VEgoStopping = 15` 설정은 v3 그대로 유지하여 **v1 같은 크립 재발 확률을 0%**로 고정.
2. **바퀴 잠김 직전(`0.9 → 0.25 km/h`) 소프트 착륙**: `StopReq = 1`(`stopping` 모드)이 켜진 후 바퀴가 아직 도는 최후의 0.5초(`0.9 → 0.25 km/h`) 동안만 `aReq`를 **`-0.38 m/s²`로 살짝 풀어서** ESC의 자체 과제동(`-0.73 m/s²`)을 막고, 바퀴가 멈추는 **`0.25 km/h` (`0.07 m/s`) 이하가 되는 순간 즉시 `-0.50 m/s²`로 잠가** 모터 토크(`tqi = 0.0`)를 완전 차단.

### 💻 v4 코드 (`v3 → v4` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
         if stopping:
-          accel = float(min(accel, -0.50))
+          stop_hold = float(np.interp(CS.out.vEgo, [0.07, 0.25], [-0.50, -0.38]))
+          accel = float(min(accel, stop_hold))
         elif actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and actuators.aTarget < -0.05:
-          creep_comp = float(np.interp(CS.out.vEgo, [0.3, 1.2, 1.8], [-0.40, -0.35, 0.0]))
+          creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.45, 1.2, 1.8], [-0.32, -0.40, -0.35, 0.0]))
           fade_by_target = float(np.interp(actuators.aTarget, [-0.25, -0.05], [1.0, 0.0]))
           accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```

### 📈 v4 주행 로그(`20261019\v4적용후 정차_다른사람차`) 20Hz 분석 결과
- **감속 자체는 매끄러움**: `20 → 2.5 km/h` 접근 감속은 흔들림이나 크립 없이 부드럽게 진행됨.
- **마지막 바퀴 잠김 직전 충격이 남아있던 이유 3가지**:
  1. **`min(accel, stop_hold)` 버그**: `stopping` 진입 후 0.1초 만에 `longcontrol.py`의 기본 `accel`이 `-0.50`으로 내려가면서 `min(-0.50, -0.38) = -0.50`이 되어 `stop_hold(-0.38)`가 0.1초 만에 무력화됨.
  2. **현대/기아 ESC의 `StopReq = 1` 강제 급제동 클램프**: 바퀴가 아직 구르는 중(`1.0 → 0.4 km/h`)에 `StopReq = 1` 신호를 보내면 0.15초 뒤 ESC 하드웨어가 자체적으로 `accRef`와 `lonAc`를 **`-0.94 ~ -1.00 m/s²`까지 강제로 내리꽂아** 바퀴가 멈추는 순간 `+5.0 m/s³`의 차체 반동 충격 발생.
  3. **`2.3 → 1.0 km/h` PID 과감속 누적**: `pid` 제어기 출력(`-0.59 → -0.38`)에 `-0.40`이 그대로 더해져 `1.1 km/h` 진입 시점부터 이미 차체 가속도(`lonAc`)가 `-0.81 m/s²`로 강하게 눌려 있었음.

---

---

## 🌟 [v5] 진짜 리무진 정차 (`min` 버그 수정 + 바퀴 정지 전 `StopReq=0` 유지 + 말기 압력 페더링)

### 🎯 무엇을 바꿨나? (`v4 → v5` 핵심 수정 3가지)
1. **바퀴가 실제로 멈출 때까지(`not CS.out.standstill`) `StopReq = 0` 유지 + 직접 할당 페더링**:
   - `min()` 버그를 제거하고, 바퀴가 아직 회전 중인 마지막 `1.0 → 0.375 km/h` 동안은 `stopping = False` (`StopReq = 0`)를 유지해 **ESC의 `-1.00 m/s²` 강제 급제동 클램프를 원천 차단**하고 `accel`을 **`-0.34 → -0.24 m/s²`로 직접 페더링**합니다.
   - 만약 경사로 등에서 실제 감속도(`CS.out.aEgo`)가 약해지면 즉시 제동력을 보강(`a_boost`)하고 `-0.04 m/s²` 이상이면 즉시 `StopReq = 1`로 잠그는 **폐루프 안전장치**로 크립 재발을 100% 차단합니다.
2. **바퀴 회전이 멈춘 직후(`CS.out.standstill == True`) 즉시 `StopReq = 1` + `-0.50 m/s²` 홀드 체결**:
   - 휠 스피드 센서가 정지(`0.375 km/h` 이하)를 감지한 순간 즉시 `StopReq = 1`과 `-0.50 m/s²`를 걸어, **이미 멈춘 바퀴를 반동 충격 없이 완벽히 고정**합니다.
3. **`2.3 → 1.0 km/h` (`pid` 말기) 압력 릴리즈 + 저속 `JerkUpperLimit` 상향(`1.5 m/s³`)**:
   - 정상 감속 중(`aEgo < -0.08`)일 때 `2.3 → 1.0 km/h` 구간의 과도한 음수 `aReq`를 **`-0.75 → -0.34 m/s²`로 미리 풀어주고**, 저속(`vEgo < 0.7 m/s`)에서 `jerk_u` 최소값을 `1.5 m/s³`로 높여 ESC가 브레이크 압력을 지연 없이 빼주도록 합니다.

### 💻 v5 코드 (`v4 → v5` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
         if stopping:
-          stop_hold = float(np.interp(CS.out.vEgo, [0.07, 0.25], [-0.50, -0.38]))
-          accel = float(min(accel, stop_hold))
+          if not CS.out.standstill and CS.out.aEgo < -0.04 and actuators.aTarget > -1.0:
+            stopping = False
+            stop_feather = float(np.interp(CS.out.vEgo, [0.10, 0.28], [-0.24, -0.34]))
+            a_boost = float(np.interp(CS.out.aEgo, [-0.18, -0.04], [0.0, -0.20]))
+            accel = float(stop_feather + a_boost)
+          else:
+            accel = float(min(accel, -0.50))
         elif actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and actuators.aTarget < -0.05:
-          creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.45, 1.2, 1.8], [-0.32, -0.40, -0.35, 0.0]))
+          creep_comp = float(np.interp(CS.out.vEgo, [0.28, 0.70, 1.2, 1.8], [-0.16, -0.40, -0.35, 0.0]))
           fade_by_target = float(np.interp(actuators.aTarget, [-0.25, -0.05], [1.0, 0.0]))
           accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
+          if CS.out.vEgo < 0.65 and actuators.aTarget > -0.60:
+            feather_floor = float(np.interp(CS.out.vEgo, [0.28, 0.65], [-0.34, -0.75]))
+            decel_ok = float(np.interp(CS.out.aEgo, [-0.25, -0.08], [1.0, 0.0]))
+            accel = float(accel + max(0.0, feather_floor - accel) * decel_ok)
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```
*(위치 2의 `make_jerk`에는 `if CS.out.vEgo < 0.7: self.jerk_u = max(self.jerk_u, 1.5)`가 함께 적용됨)*

### 📈 v5 주행 로그(`20261020\정차` 4개 파일) 20Hz 분석 결과
- **확실히 검증된 성과 (`27da8b822f--2, 3, 5`)**:
  - `StopReq = 0` 유지 페더링 덕분에 `v4`까지 존재하던 `-0.94 ~ -1.00 m/s²` 강제 유압 클램프가 완전히 사라지고, `0.4 km/h` 직전 실감속도(`lonAc`)가 **`-0.03 ~ -0.13 m/s²`까지 스르르 풀리는 것**이 확인됨 (`27da8b822f--2` 정차1은 반동 충격 0 달성!).
- **새로 발견된 2가지 문제점 (→ v6 설계 이유)**:
  1. **`017e8b9902--7`: `1.8 km/h` 감속 정체 및 `StopReq = 0 ↔ 1` 4회 브레이크 펌핑 현상**:
     - `2.1 km/h`에서 `feather_floor`가 `aReq`를 `-1.04 → -0.68 → -0.58`로 급격히 풀어버려 모터 크립 토크(`tqi = 4.3 Nm`)에 의해 `1.8 km/h`에서 감속이 멈칫함.
     - 이어서 `d < 4.0m` 조건으로 `1.8 km/h`에서 `stopping`에 조기 진입했을 때, 속도 제한 없이 `-0.34`로 풀어버리고 래치(Latch)가 없어 **`StopReq = 0 ↔ 1`이 4회 왕복 펌핑**하며 `3.3m → 2.4m`까지 밀려 운전자가 브레이크를 밟음.
  2. **`27da8b822f--3, 5`: 마지막 `0.37 → 0.20 km/h` (0.45초) 조기 `standstill` 재가압**:
     - 오픈파일럿 `CS.out.standstill`(`0.375 km/h`)이 실제 ESC 정차 비트(`TCS13.StandStill == 1`, `0.20 km/h`)보다 **0.45초 일찍** 켜지면서, 다 풀렸던 브레이크(`-0.09 ~ -0.13`)가 마지막 0.45초 동안 `-0.35 ~ -0.50 m/s²`로 살짝 재가압됨.

---

---

## 🛋️ [v6] 단방향 래치(`stop_req_latched`) + ESC 실정차(`TCS13.StandStill`) 동기화 리무진 정차

### 🎯 무엇을 바꿨나? (`v5 → v6` 핵심 수정 3가지)
1. **`pid` 구간 `feather_floor` 제거 (검증된 `v3` 크립 보상으로 복원)**:
   - `2.1 → 1.8 km/h`에서 브레이크가 갑자기 빠져 감속이 정체되는 현상을 100% 제거했습니다.
2. **극저속(`vEgo < 0.23 m/s = 0.83 km/h`) 전용 페더링 + 단방향 래치(`self.stop_req_latched`)**:
   - 만약 `1.8 km/h`에서 일찍 `stopping`에 진입하더라도 `0.83 km/h`까지는 절대 브레이크를 풀지 않고(`accel = min(accel, -0.60)`) 확실하게 감속시킵니다.
   - 한 번 `StopReq = 1`이 켜지면 정차가 끝날 때까지 **절대 다시 `StopReq = 0`으로 풀리지 않는 단방향 래치**를 적용해 `0 ↔ 1` 브레이크 펌핑 현상을 원천 차단했습니다.
3. **실제 ESC 정차 비트(`TCS13.StandStill == 1` 또는 `vEgo < 0.05 m/s`) 동기화**:
   - `0.375 km/h`에서 0.45초 일찍 켜지던 `CS.out.standstill` 대신 실제 ESC 정차 시점(`0.18 km/h`)까지 `StopReq = 0` 페더링을 유지하여 마지막 0.45초 재가압 반동까지 없애려 시도했습니다.

### 💻 v6 코드 (`v5 → v6` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
         if stopping:
-          if not CS.out.standstill and CS.out.aEgo < -0.04 and actuators.aTarget > -1.0:
-            stopping = False
-            stop_feather = float(np.interp(CS.out.vEgo, [0.10, 0.28], [-0.24, -0.34]))
-            a_boost = float(np.interp(CS.out.aEgo, [-0.18, -0.04], [0.0, -0.20]))
-            accel = float(stop_feather + a_boost)
-          else:
-            accel = float(min(accel, -0.50))
-        elif actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and actuators.aTarget < -0.05:
-          creep_comp = float(np.interp(CS.out.vEgo, [0.28, 0.55, 1.2, 1.8], [-0.25, -0.40, -0.35, 0.0]))
-          fade_by_target = float(np.interp(actuators.aTarget, [-0.25, -0.05], [1.0, 0.0]))
-          accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
-          if CS.out.vEgo < 0.65 and CS.out.aEgo < -0.08 and actuators.aTarget > -0.8:
-            feather_floor = float(np.interp(CS.out.vEgo, [0.28, 0.65], [-0.34, -0.75]))
-            decel_ok = float(np.interp(CS.out.aEgo, [-0.25, -0.08], [1.0, 0.0]))
-            accel = float(accel + max(0.0, feather_floor - accel) * decel_ok)
+          esp_standstill = bool(CS.cp is not None and "TCS13" in CS.cp.vl and CS.cp.vl["TCS13"]["StandStill"] == 1)
+          real_standstill = bool(esp_standstill or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
+          if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo < 0.23 and CS.out.aEgo >= -0.01) or CS.out.aEgo > 0.05:
+            self.stop_req_latched = True
+          if not getattr(self, "stop_req_latched", False):
+            stopping = False
+            if CS.out.vEgo < 0.23:
+              stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.23], [-0.24, -0.34]))
+              min_decel = float(np.interp(CS.out.vEgo, [0.05, 0.23], [-0.04, -0.14]))
+              a_boost = float(np.interp(CS.out.aEgo - min_decel, [0.0, 0.12], [0.0, -0.18]))
+              accel = float(stop_feather + a_boost)
+            else:
+              accel = float(min(accel, -0.60))
+          else:
+            accel = float(min(accel, -0.50))
+        else:
+          self.stop_req_latched = False
+          if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and actuators.aTarget < -0.05:
+            creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.50, 1.2, 1.8], [-0.30, -0.40, -0.35, 0.0]))
+            fade_by_target = float(np.interp(actuators.aTarget, [-0.25, -0.05], [1.0, 0.0]))
+            accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```

### 📈 v6 주행 로그(`20261020/v6적용후_다른차`, `20261021/정차`) 100Hz(`WHL_PUL11`) 초정밀 분석 결과
- **해결된 점**: `StopReq = 0 ↔ 1` 왕복 브레이크 펌핑은 0회로 완전 해결됨.
- **여전히 정지 직전 충격이 남아있던 3가지 물리적 원인**:
  1. **실제 바퀴 잠김은 `0.18 km/h`가 아니라 `0.47 ~ 0.48 km/h` (`vEgo = 0.13 m/s`)에서 발생**:
     - 휠 펄스 카운터(`WHL_PUL11`) 100Hz 분석 결과, 바퀴의 물리적 회전이 완전히 멈추는 마지막 펄스는 두 로그 모두 **`wAvg = 0.47 ~ 0.48 km/h` (`vEgo = 0.13 m/s`)**에서 발생했고, 그 이하(`0.47 → 0.09 km/h`)는 이미 멈춘 바퀴의 센서 타임아웃 감쇠($1/\Delta t$)였음.
     - 즉 `v6`의 감압 구간(`0.23 → 0.05 m/s`) 중 절반 이상이 **바퀴가 이미 잠긴 뒤**에 실행되어, 실제 바퀴가 멈추는 `0.47 km/h` 순간에는 `lonAc = -0.41 ~ -0.74 m/s²`의 강한 유압이 걸린 채 락업됨.
  2. **`pid → stopping` 전환 순간 0.01초 만의 `aReq` 계단식 점프**:
     - `00000301`: `t=39.87s`(`0.74 km/h`)에 `aReq`가 0.01초 만에 **`-0.55 → -0.32 m/s²` (`+0.23` 급해제)** 점프하여 차가 멈추다 말고 앞으로 재가속(`lonAc = +0.12 m/s²`)된 뒤, `t=40.25s`에 비상 래치(`StopReq=1, -0.50`)가 터져 **`lonAc = -0.74 m/s²`로 급제동 락업**됨.
     - `00000300`: `t=39.29s`(`0.59 km/h`)에 `aReq`가 0.01초 만에 **`-0.09 → -0.36 m/s²` (`-0.27` 급가압)** 점프하여 바퀴가 멈추는 순간 **`lonAc = -0.47 m/s²`**로 락업됨.
  3. **`CS.out.aEgo` 칼만 필터의 `0.20초` 지연**:
     - 실제 종가속도(`ESP12.LONG_ACCEL`)보다 `CS.out.aEgo`가 0.20초 늦게 반응해 `a_boost` 타이밍이 늦고 비상 래치가 뒤늦게 격발됨.

---

---

## 🔬 [v7] 100Hz 휠 펄스 실정지(`0.47 km/h`) 조준 페더링 + `aReq` 슬루레이트 제한 + 무지연 `ESP12` 피드백

### 🎯 무엇을 바꿨나? (`v6 → v7` 핵심 수정 3가지)
1. **실제 바퀴 정지 시점(`vEgo = 0.13 m/s = 0.47 km/h`) 조준 선제 감압**:
   - `pid` 말기(`1.6 → 0.65 km/h`)부터 `creep_comp`를 `-0.40 → -0.24 m/s²`로 부드럽게 줄이고, `stopping` 페더링을 `0.35 → 0.13 m/s`(`1.26 → 0.47 km/h`) 구간에서 실행하여 **타이어가 실제로 멈추는 `0.47 km/h`(`0.13 m/s`) 도달 전에 목표 압력이 `-0.28 m/s²`까지 미리 빠져 있도록** 수정했습니다.
2. **양방향 슬루레이트 제한기(`self.accel_feather_last`) — 0.01초 계단 점프 0회**:
   - `pid → stopping` 전환 및 페더링 중 브레이크 해제 속도를 **최대 `+0.35 m/s³/s`(`+0.0035/frame`)**, 가압 속도를 **최대 `-0.60 m/s³/s`(`-0.006/frame`)**로 제한하여, `-0.55 → -0.32` 급해제(재가속 후 급제동)와 `-0.09 → -0.36` 급가압 충격을 원천 제거했습니다.
3. **무지연 실시간 가속도(`ESP12.LONG_ACCEL`, 지연 `0.00초`) 피드백 + 락업 후 반동 오작동 차단**:
   - `0.20초` 느린 `CS.out.aEgo` 대신 ESC 센서 직결 **`CS.cp.vl["ESP12"]["LONG_ACCEL"]` (`lon_ac`)**으로 지연 없이 `a_boost`를 계산하고, 바퀴가 이미 멈춘 `vEgo <= 0.14 m/s`(`0.50 km/h` 이하)에서의 서스펜션 복원 반동에는 비상 래치나 `a_boost`가 반응하지 않도록 분리했습니다.

### 💻 v7 코드 (`v6 → v7` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
         if stopping:
           esp_standstill = bool(CS.cp is not None and "TCS13" in CS.cp.vl and CS.cp.vl["TCS13"]["StandStill"] == 1)
           real_standstill = bool(esp_standstill or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
-          if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo < 0.23 and CS.out.aEgo >= -0.01) or CS.out.aEgo > 0.05:
+          lon_ac = float(CS.cp.vl["ESP12"]["LONG_ACCEL"]) if (CS.cp is not None and "ESP12" in CS.cp.vl and "LONG_ACCEL" in CS.cp.vl["ESP12"]) else float(CS.out.aEgo)
+          if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo > 0.14 and lon_ac > 0.04) or CS.out.aEgo > 0.06:
             self.stop_req_latched = True
           if not getattr(self, "stop_req_latched", False):
             stopping = False
-            if CS.out.vEgo < 0.23:
-              stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.23], [-0.24, -0.34]))
-              min_decel = float(np.interp(CS.out.vEgo, [0.05, 0.23], [-0.04, -0.14]))
-              a_boost = float(np.interp(CS.out.aEgo - min_decel, [0.0, 0.12], [0.0, -0.18]))
-              accel = float(stop_feather + a_boost)
+            if CS.out.vEgo < 0.35:
+              stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.13, 0.22, 0.35], [-0.26, -0.28, -0.36, -0.48]))
+              min_decel = float(np.interp(CS.out.vEgo, [0.08, 0.13, 0.25], [0.02, -0.10, -0.22]))
+              a_boost = float(np.interp(lon_ac - min_decel, [0.0, 0.15], [0.0, -0.20]))
+              target_accel = float(stop_feather + a_boost)
+              prev_accel = float(getattr(self, "accel_feather_last", accel))
+              accel = float(np.clip(target_accel, prev_accel - 0.006, prev_accel + 0.0035))
             else:
-              accel = float(min(accel, -0.60))
+              accel = float(min(accel, -0.55))
+            self.accel_feather_last = float(accel)
           else:
             accel = float(min(accel, -0.50))
+            self.accel_feather_last = float(accel)
         else:
           self.stop_req_latched = False
           if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and actuators.aTarget < -0.05:
-            creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.50, 1.2, 1.8], [-0.30, -0.40, -0.35, 0.0]))
+            creep_comp = float(np.interp(CS.out.vEgo, [0.18, 0.45, 1.2, 1.8], [-0.24, -0.40, -0.35, 0.0]))
             fade_by_target = float(np.interp(actuators.aTarget, [-0.25, -0.05], [1.0, 0.0]))
             accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
+          self.accel_feather_last = float(accel)
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```
*(위치 2의 `make_jerk`에는 `if CS.out.vEgo < 0.7: self.jerk_u = max(self.jerk_u, 2.0)` 적용)*

### 📈 v7 주행 로그(`20261021/v7적용후 정차` 4건) 분석 결과
- **확실히 해결된 점**: 평지 및 완경사 3건(`302--13`, `303--14`, `303--16`)에서 **최종 정지 순간(`0.5 → 0.0 km/h`)의 차체 앞뒤 반동(`ΔdevAx`)이 `0.26 ~ 0.31 m/s²` (`v6` 대비 -65~72% 감소, 피칭 각속도 `0.10 ~ 0.15 deg/s`)** 로 줄어들며 정지 충격이 거의 사라짐.
- **남은 문제 (정지 직전 `5.5 → 0.9 km/h` 구간의 살짝 울컥거림 & 오르막 조기 래치)**:
  1. **`pid` 구간 `creep_comp` 과중첩으로 인한 역가압 울컥거림 (`6.0 → 2.0 km/h`)**: 상위 제어기(`actAc`)가 브레이크를 서서히 푸는 도중 `creep_comp`(`0.0 → -0.40`)가 강하게 더해져 실제 명령 `aReq`가 `-0.93 → -1.06` (`302--13`), `-1.28 → -1.42` (`303--16`)로 **오히려 더 세게 밟히는 역전 현상** 발생 → 회생제동 종료(`2.8 km/h`) 전후로 `4.0 km/h`와 `2.0 km/h`에서 차가 두 번 살짝 울컥 잡힘.
  2. **`stopping` 진입 시 `vEgo >= 0.35 m/s` 분기의 슬루레이트 우회 단차**: `303--16`(`1.29 km/h = 0.358 m/s`)에서 `vEgo < 0.35` 조건을 벗어나 `else: min(accel, -0.55)`를 타면서 0.01초 만에 `aReq`가 `-0.83 → -0.55`(`+0.28` 급해제)로 점프함.
  3. **페더링 중 `a_boost` 되밟기(Re-braking) 및 오르막 중력 오프셋**: 압력을 빼는 도중 `a_boost`가 브레이크를 다시 `-0.50 → -0.56`으로 되밟는 헌팅이 발생하고, `303--8`(2.2° 오르막)에서는 `ESP12.LONG_ACCEL`의 중력 성분(`+0.38 m/s²`) 때문에 `0.86 km/h`에서 `StopReq = 1`이 조기 체결됨.

---

---

## 👑 [v8] 정지 직전(`5.5 → 0.9 km/h`) 울컥거림 3종 완전 제거 + 단방향 단조 감압 + 오르막 중력 보정

### 🎯 무엇을 바꿨나? (`v7 → v8` 핵심 수정 4가지)
1. **`pid` 구간 `creep_comp` 비례 감쇠(`fade_by_accel`) 및 크기 최적화 (`6.0 → 1.5 km/h` 역가압 울컥거림 제거)**:
   - 이미 상위 제어기(`accel`)가 강하게 제동 중(`-0.80 m/s²` 이하)일 때는 `fade_by_accel = 0.25`로 보정량을 줄이고, 브레이크가 풀려 크립 위험이 생기는 구간(`-0.80 → -0.30 m/s²`)에서만 점진적으로 `creep_comp`(`최대 -0.24 m/s²`)가 채워지도록 수정하여 **`6.5 → 0.8 km/h` 전 구간에서 `aReq`가 100% 단조 증가(연속 릴리즈)** 하도록 만들었습니다.
2. **`stopping` 전 구간 슬루레이트 제한 통합 (`if CS.out.vEgo < 0.35:` 분기 제거)**:
   - `stopping`에 몇 km/h로 진입하든 예외 분기(`else:`) 없이 무조건 `self.accel_feather_last`에서 슬루레이트 제한기를 거쳐 이어받도록 통합했습니다.
3. **단방향 단조 릴리즈(Monotonic Release) 게이트 — 페더링 중 '브레이크 되밟기' 원천 차단**:
   - 정상 감속 중(`eff_ac <= -0.06 m/s²`)일 때는 `down_step = 0.0`으로 고정해 **풀던 브레이크를 다시 밟는(Re-braking) 현상을 차단**하고, 감속이 약해질 때(`-0.06 < eff_ac <= -0.03 m/s²`)는 압력을 그대로 홀드(`up_step = 0.0, down_step = 0.0`)하며, 감속이 거의 사라질 때(`eff_ac > -0.03 m/s²`)만 미세 가압(`down_step = 0.005`)을 허용합니다.
4. **오르막 중력 가속도 오프셋 제거 (`eff_ac = min(lon_ac, CS.out.aEgo + 0.10)`) + 저속 `jerk_u` 연속 보간**:
   - `ESP12.LONG_ACCEL`의 오르막 중력 성분($+g\sin\theta$)을 `CS.out.aEgo + 0.10` 상한으로 걸러내어 오르막 조기 래치를 막고, `jerk_u`도 `1.4 → 0.5 m/s` 구간에서 `0.8 → 2.0`으로 매끄럽게 보간했습니다.

### 💻 v8 코드 (`v7 → v8` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
         if stopping:
           esp_standstill = bool(CS.cp is not None and "TCS13" in CS.cp.vl and CS.cp.vl["TCS13"]["StandStill"] == 1)
           real_standstill = bool(esp_standstill or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
           lon_ac = float(CS.cp.vl["ESP12"]["LONG_ACCEL"]) if (CS.cp is not None and "ESP12" in CS.cp.vl and "LONG_ACCEL" in CS.cp.vl["ESP12"]) else float(CS.out.aEgo)
-          if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo > 0.14 and lon_ac > 0.04) or CS.out.aEgo > 0.06:
+          eff_ac = float(min(lon_ac, CS.out.aEgo + 0.10))
+          if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo > 0.14 and eff_ac > 0.04) or CS.out.aEgo > 0.06:
             self.stop_req_latched = True
           if not getattr(self, "stop_req_latched", False):
             stopping = False
-            if CS.out.vEgo < 0.35:
-              stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.13, 0.22, 0.35], [-0.26, -0.28, -0.36, -0.48]))
-              min_decel = float(np.interp(CS.out.vEgo, [0.08, 0.13, 0.25], [0.02, -0.10, -0.22]))
-              a_boost = float(np.interp(lon_ac - min_decel, [0.0, 0.15], [0.0, -0.20]))
-              target_accel = float(stop_feather + a_boost)
-              prev_accel = float(getattr(self, "accel_feather_last", accel))
-              accel = float(np.clip(target_accel, prev_accel - 0.006, prev_accel + 0.0035))
-            else:
-              accel = float(min(accel, -0.55))
+            stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.13, 0.22, 0.38], [-0.26, -0.28, -0.35, -0.48]))
+            min_decel = float(np.interp(CS.out.vEgo, [0.08, 0.13, 0.25], [0.02, -0.06, -0.14]))
+            a_boost = float(np.interp(eff_ac - min_decel, [0.0, 0.15], [0.0, -0.18]))
+            target_accel = float(stop_feather + a_boost)
+            prev_accel = float(getattr(self, "accel_feather_last", accel))
+            down_step = 0.005 if (CS.out.vEgo > 0.14 and eff_ac > -0.03) else 0.0
+            up_step = 0.0 if (CS.out.vEgo > 0.14 and eff_ac > -0.06) else 0.0035
+            accel = float(np.clip(target_accel, prev_accel - down_step, prev_accel + up_step))
             self.accel_feather_last = float(accel)
           else:
             accel = float(min(accel, -0.50))
             self.accel_feather_last = float(accel)
         else:
           self.stop_req_latched = False
-          if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.8 and actuators.aTarget < -0.05:
-            creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.50, 1.2, 1.8], [-0.30, -0.40, -0.35, 0.0]))
-            fade_by_target = float(np.interp(actuators.aTarget, [-0.25, -0.05], [1.0, 0.0]))
-            accel = float(np.clip(accel + creep_comp * fade_by_target, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
+          if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.6 and actuators.aTarget < -0.05:
+            creep_comp = float(np.interp(CS.out.vEgo, [0.18, 0.40, 1.0, 1.6], [-0.18, -0.24, -0.20, 0.0]))
+            fade_by_target = float(np.interp(actuators.aTarget, [-0.20, -0.05], [1.0, 0.0]))
+            fade_by_accel = float(np.interp(accel, [-0.80, -0.30], [0.25, 1.0]))
+            accel = float(np.clip(accel + creep_comp * fade_by_target * fade_by_accel, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
           self.accel_feather_last = float(accel)
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```
*(위치 2의 `make_jerk`에는 `if CS.out.vEgo < 1.4: self.jerk_u = max(self.jerk_u, float(np.interp(CS.out.vEgo, [0.5, 1.4], [2.0, 0.8])))` 적용)*

### 📈 v8 주행 로그(`rlog 8`, `rlog 9`) 결과 및 남은 1% 아쉬움
- **완벽히 해결된 점**: `6.4 → 0.2 km/h` 전 구간 역방향 재가압 `0회`, `stopping` 진입 단차 `0.00 m/s²`, 정지 순간 반동 `ΔdevAx = 0.09 ~ 0.14 m/s²` (`pitchR = -0.03 ~ -0.02 deg/s`) 달성.
- **남은 아쉬움**: 마지막 `0.8 → 0.3 km/h` 구간에서 `stop_feather`가 `-0.27 ~ -0.29 m/s²`까지 풀리면서 니로 EV의 저속 크립 토크(`tqi = 5.5 ~ 5.9%`)와 거의 비겨, `1.0 → 0.0 km/h` 정지 시간이 `1.10 ~ 1.23초`(`devAx = -0.04 ~ -0.07 m/s²`)로 살짝 늘어지는(Tail Drag) 성향이 발생함.

---

---

## 🏆 [v9] 정지 충격 0·울컥거림 0 유지 + 마지막 `1.0 → 0.0 km/h` 늘어짐 제거

### 🎯 무엇을 바꿨나? (`v8 → v9` 핵심 수정 3가지)
1. **페더링 하한선(`stop_feather`) 상향 (`-0.26 → -0.31 m/s²`) — 저속 크립 토크(`tqi = 5.9%`) 제압**:
   - `[0.05, 0.14, 0.25, 0.42] → [-0.31, -0.35, -0.42, -0.52]`로 목표치를 상향해 마지막 순간까지 `-0.12 ~ -0.15 m/s²`의 기분 좋은 잔류 감속도를 유지하고, `1.0 → 0.0 km/h` 정지 시간을 `1.2초 → 0.55초`로 절반 단축했습니다.
2. **속도별 `min_decel` 연동 '비례 감압 댐퍼(Proportional Release Damper)' 적용**:
   - `min_decel = np.interp(vEgo, [0.08, 0.14, 0.25, 0.40], [-0.05, -0.12, -0.20, -0.30])`을 기준으로, 감속도가 약해질수록 브레이크 해제 속도(`up_step`)가 `0.0032 → 0.0`으로 자동 감쇠되도록 설계하여 **되밟기(울컥거림) 없이도 마지막 늘어짐을 원천 차단**했습니다.
3. **`pid` 저속(`2.0 → 0.9 km/h`) `creep_comp` 평탄화 (`-0.26 m/s²` 유지)**:
   - `1.6 → 1.0 m/s` 진입부는 `v8`과 동일하게(`0.0 → -0.20`) 유지하고, `0.55 → 0.25 m/s` 구간에서는 `-0.26 m/s²`를 일정하게 유지하여 `stopping` 진입 전 감속 에너지를 지켰습니다.

### 💻 v9 코드 (`v8 → v9` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
         if stopping:
           esp_standstill = bool(CS.cp is not None and "TCS13" in CS.cp.vl and CS.cp.vl["TCS13"]["StandStill"] == 1)
           real_standstill = bool(esp_standstill or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
           lon_ac = float(CS.cp.vl["ESP12"]["LONG_ACCEL"]) if (CS.cp is not None and "ESP12" in CS.cp.vl and "LONG_ACCEL" in CS.cp.vl["ESP12"]) else float(CS.out.aEgo)
           eff_ac = float(min(lon_ac, CS.out.aEgo + 0.10))
           if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo > 0.14 and eff_ac > 0.04) or CS.out.aEgo > 0.06:
             self.stop_req_latched = True
           if not getattr(self, "stop_req_latched", False):
             stopping = False
-            stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.13, 0.22, 0.38], [-0.26, -0.28, -0.35, -0.48]))
-            min_decel = float(np.interp(CS.out.vEgo, [0.08, 0.13, 0.25], [0.02, -0.06, -0.14]))
+            stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.14, 0.25, 0.42], [-0.31, -0.35, -0.42, -0.52]))
+            min_decel = float(np.interp(CS.out.vEgo, [0.08, 0.14, 0.25, 0.40], [-0.05, -0.12, -0.20, -0.30]))
             a_boost = float(np.interp(eff_ac - min_decel, [0.0, 0.15], [0.0, -0.18]))
             target_accel = float(stop_feather + a_boost)
             prev_accel = float(getattr(self, "accel_feather_last", accel))
-            down_step = 0.005 if (CS.out.vEgo > 0.14 and eff_ac > -0.03) else 0.0
-            up_step = 0.0 if (CS.out.vEgo > 0.14 and eff_ac > -0.06) else 0.0035
+            down_step = 0.005 if (CS.out.vEgo > 0.14 and eff_ac > -0.02) else 0.0
+            up_step = float(np.interp(eff_ac - min_decel, [-0.08, 0.02], [0.0032, 0.0])) if CS.out.vEgo > 0.10 else 0.0032
             accel = float(np.clip(target_accel, prev_accel - down_step, prev_accel + up_step))
             self.accel_feather_last = float(accel)
           else:
             accel = float(min(accel, -0.50))
             self.accel_feather_last = float(accel)
         else:
           self.stop_req_latched = False
           if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.6 and actuators.aTarget < -0.05:
-            creep_comp = float(np.interp(CS.out.vEgo, [0.18, 0.40, 1.0, 1.6], [-0.18, -0.24, -0.20, 0.0]))
+            creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.55, 1.0, 1.6], [-0.26, -0.26, -0.20, 0.0]))
             fade_by_target = float(np.interp(actuators.aTarget, [-0.20, -0.05], [1.0, 0.0]))
             fade_by_accel = float(np.interp(accel, [-0.80, -0.30], [0.25, 1.0]))
             accel = float(np.clip(accel + creep_comp * fade_by_target * fade_by_accel, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
           self.accel_feather_last = float(accel)
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```

### 📈 v9 주행 로그(`00000305--1`) 결과 및 남은 1% 아쉬움
- **완벽히 해결된 점**: `6.4 → 0.8 km/h` 전 구간 역방향 재가압 `0회`, `stopping` 진입 단차 `0.00 m/s²`, `1.0 km/h → 정차` 시간 **`1.01초`** (`v8` `1.45초` 대비 늘어짐 완전 해소).
- **남은 아쉬움**: ① 바퀴가 멈추는 마지막 순간(`0.25 km/h`, `106.43s`)에도 `stop_feather = -0.31 m/s²` 하한선에 묶여 `lonAc = -0.32 m/s²`로 타이어가 잠기면서 **1차 반동(`devAx = +0.20 m/s²`, `pitchR = +0.13 deg/s`)** 이 생겼고, ② `StandStill = 1` 진입 순간(`106.60s`) `aReq`가 `0.01초` 만에 `-0.31 → -0.51 m/s²`로 급강하하여 `0.25초` 뒤 ESC(`accRef = -0.34 m/s²`)가 차체를 다시 뒤로 잡아당기는 **2차 반동(`pitchR = -0.18 deg/s`)** 이 발생함.

---

---

## 💎 [v10] `v9`의 쫀득한 정차(`1.01초`)·울컥거림 0 유지 + 정지 직후 1·2차 미세반동 제거

### 🎯 무엇을 바꿨나? (`v9 → v10` 핵심 수정 2가지)
1. **2단 분리형 `stop_feather` — `1.5 → 0.58 km/h`는 `v9`의 쫀득한 감속 유지, 마지막 `0.50 → 0.18 km/h` 휠 정지 순간만 `-0.26 m/s²`로 릴리즈 (1차 반동 제거)**:
   - `stop_feather = np.interp(vEgo, [0.05, 0.11, 0.16, 0.25, 0.42], [-0.26, -0.28, -0.34, -0.42, -0.52])` 및 `min_decel = np.interp(vEgo, [0.06, 0.12, 0.25, 0.40], [-0.02, -0.09, -0.20, -0.30])` 적용.
   - `0.58 km/h`(`0.16 m/s`)까지는 `v9`와 똑같이 감속하여 늘어짐을 완벽히 막고, 바퀴가 멈추기 직전 마지막 `0.25초`(`0.50 → 0.25 km/h`)에만 압력을 `-0.27 m/s²`까지 빼주어 타이어가 잠기는 순간 서스펜션 탄성 에너지를 0으로 만듭니다.
2. **정지 홀드(`stop_req_latched == True`) 진입 시 '소프트 홀드 램프(Soft Hold Ramp, `-0.0035/frame`)' 적용 (2차 반동 제거)**:
   - `StopReq = 1` 신호는 즉시 켜서 모터 크립 토크(`tqi → 0%`)를 `0.03초` 만에 바로 끄되, 유압 목표 가속도(`accel`)는 `0.01초` 만에 `-0.50 m/s²`로 내리꽂지 않고 직전 페더링 값(`prev_accel ≈ -0.27 m/s²`)에서 `-0.50 m/s²`까지 `0.65초` 동안 부드럽게(`max(min(accel, -0.50), prev_accel - 0.0035)`) 눌러주어 정지 직후 ESC가 차체를 뒤로 다시 낚아채는 2차 반동(`pitchR = -0.18 deg/s`)을 원천 차단했습니다.

### 💻 v10 코드 (`v9 → v10` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
         if stopping:
           esp_standstill = bool(CS.cp is not None and "TCS13" in CS.cp.vl and CS.cp.vl["TCS13"]["StandStill"] == 1)
           real_standstill = bool(esp_standstill or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
           lon_ac = float(CS.cp.vl["ESP12"]["LONG_ACCEL"]) if (CS.cp is not None and "ESP12" in CS.cp.vl and "LONG_ACCEL" in CS.cp.vl["ESP12"]) else float(CS.out.aEgo)
           eff_ac = float(min(lon_ac, CS.out.aEgo + 0.10))
           if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo > 0.14 and eff_ac > 0.04) or CS.out.aEgo > 0.06:
             self.stop_req_latched = True
           if not getattr(self, "stop_req_latched", False):
             stopping = False
-            stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.14, 0.25, 0.42], [-0.31, -0.35, -0.42, -0.52]))
-            min_decel = float(np.interp(CS.out.vEgo, [0.08, 0.14, 0.25, 0.40], [-0.05, -0.12, -0.20, -0.30]))
+            stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.11, 0.16, 0.25, 0.42], [-0.26, -0.28, -0.34, -0.42, -0.52]))
+            min_decel = float(np.interp(CS.out.vEgo, [0.06, 0.12, 0.25, 0.40], [-0.02, -0.09, -0.20, -0.30]))
             a_boost = float(np.interp(eff_ac - min_decel, [0.0, 0.15], [0.0, -0.18]))
             target_accel = float(stop_feather + a_boost)
             prev_accel = float(getattr(self, "accel_feather_last", accel))
             down_step = 0.005 if (CS.out.vEgo > 0.14 and eff_ac > -0.02) else 0.0
-            up_step = float(np.interp(eff_ac - min_decel, [-0.08, 0.02], [0.0032, 0.0])) if CS.out.vEgo > 0.10 else 0.0032
+            up_step = float(np.interp(eff_ac - min_decel, [-0.08, 0.02], [0.0032, 0.0])) if CS.out.vEgo > 0.12 else 0.0032
             accel = float(np.clip(target_accel, prev_accel - down_step, prev_accel + up_step))
             self.accel_feather_last = float(accel)
           else:
-            accel = float(min(accel, -0.50))
+            prev_accel = float(getattr(self, "accel_feather_last", accel))
+            accel = float(max(min(accel, -0.50), prev_accel - 0.0035)) if actuators.aTarget > -1.0 else float(min(accel, -0.50))
             self.accel_feather_last = float(accel)
         else:
           self.stop_req_latched = False
           if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.6 and actuators.aTarget < -0.05:
             creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.55, 1.0, 1.6], [-0.26, -0.26, -0.20, 0.0]))
             fade_by_target = float(np.interp(actuators.aTarget, [-0.20, -0.05], [1.0, 0.0]))
             fade_by_accel = float(np.interp(accel, [-0.80, -0.30], [0.25, 1.0]))
             accel = float(np.clip(accel + creep_comp * fade_by_target * fade_by_accel, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
           self.accel_feather_last = float(accel)
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```

### 📈 v10 주행 로그(`log/20261023/정차` 12회 전수) 결과 및 남은 2가지 이슈
- **완벽히 해결된 점**: 전체 11회 완전 정차 중 **8회(73%)**에서 정지 순간(`0.3 → 0.0 km/h`) `ΔdevAx = 0.15 ~ 0.25 m/s²`, `ΔpitchR = 0.13 ~ 0.25 deg/s`를 기록하며 정지 직후 미세반동이 리무진급으로 소멸됨 (`1.0 km/h → 정차` 시간 평균 `0.94초` 유지).
- **새로 포착된 2가지 이슈**:
  1. **정지 `1.5초` 전(`3.3 → 2.1 km/h`) 회생→유압 전환 구간 감속충격 (10/12회)**: `3.1 km/h`에서 니로 EV 회생제동이 꺼지고 유압으로 인계될 때 `accRef`가 `-0.88 → -0.30 m/s²`로 풀렸다가, PID 적분 누적(`actAc = -0.85 << aTarget = -0.48`) + `creep_comp(-0.22)` + 조기 활성화된 `jerk_u = 1.8`(`vEgo < 1.4`)이 겹치며 **`2.5 → 2.1 km/h`에서 `lonAc`가 `-0.30 → -0.74 m/s²`(`ΔpitchR = 0.52 ~ 0.85 deg/s`)로 다시 찍어 누르는 직전 감속충격** 발생.
  2. **간헐적 최종 정지충격 (3/11회: `308--26`, `308--13`, `307--3`)**:
     - `308--26`(내리막), `308--13`: `-0.26`까지 풀린 상태에서 바퀴가 완전히 잠기기 `0.08~0.14초` 전에 펄스 간격(`0.28s`)으로 인해 `TCS13.StandStill = 1`이 먼저 켜져, **아직 1~3칸 구르는 바퀴를 홀드 유압으로 찍어 누름(`ΔdevAx = 0.45~0.69 m/s²`)**.
     - `307--3`: `0.51 km/h(0.14 m/s)`에서 늦게 `stopping`에 진입하면서 `down_step = 0.0`에 막혀 `aReq = -0.19 m/s²`에 `1.2초`간 갇혔고, ESC가 자체 펌핑(`-0.29 m/s²`)하며 멈춤.

---

---

## 🚀 [v11] `3.3 → 2.1 km/h` 직전 감속충격(회생→유압 재클램프) 제거 + 간헐적 최종 정지충격(3/11건) 100% 차단

### 🎯 무엇을 바꿨나? (`v10 → v11` 핵심 수정 4가지)
1. **회생→유압 전환 구간(`3.8 → 1.8 km/h`) PID 과제동 블렌딩 + 재가압 방지 가드 + `creep_comp` 실차 토크 매칭 (직전 감속충격 제거)**:
   - `1.05 m/s(3.8 km/h)` 이하 일반 정차(`aTarget > -0.80`)에서 PID 적분 누적으로 `accel < aTarget - 0.12`일 때 `aTarget - 0.12` 방향으로 최대 55% 부드럽게 블렌딩하고, `creep_comp`를 `[0.22, 0.45, 0.85, 1.45] → [-0.26, -0.22, -0.08, 0.0]`으로 조정하여 `3.1 km/h` 회생 종료 지점의 과보정을 `-0.22 → -0.08 m/s²`로 대폭 낮췄습니다.
   - 또한 `0.95 m/s(3.4 km/h)` 이하에서 실제 감속도가 충분할 때(`eff_ac < -0.18 m/s²`)는 `accel = max(accel, prev_accel)`로 유압 명령이 다시 아래로 꺾이는 것을 원천 차단했습니다.
2. **`HyundaiJerk.make_jerk`의 `jerk_u` 5점 프로파일 재설계 (`vEgo < 0.65 m/s`)**:
   - `jerk_u` 부스트 시작 속도를 `1.4 m/s(5.0 km/h)`에서 **`0.65 m/s(2.34 km/h)`** 로 낮추어 `3.3 → 2.3 km/h` 회생→유압 전환 구간에서는 ESC가 급격히 브레이크를 재클램프하지 못하게 댐핑하고, `1.6 → 0.5 km/h` 페더링 구간에서는 `1.8 m/s³`로 빠르게 감압한 뒤, **`0.29 km/h(0.08 m/s)` 이하 휠 정지·홀드 구간에서는 다시 `0.9 → 0.7 m/s³`로 낮춰** 정지 직후 홀드 충격을 이중으로 차단합니다.
3. **`StandStill` 12프레임(`0.12초`) 디바운스 필터 (`self.standstill_count >= 12`) + 페더링 하한 `-0.28 m/s²` 보강 (`308--26`, `308--13` 해결)**:
   - `stop_feather` 끝단을 `-0.26 → -0.28 m/s²`(`min_decel` `-0.02 → -0.04`)로 미세 보강하고, `raw_standstill` 감지 후 **연속 12프레임(`0.12초`) 유지 시에만 `real_standstill = True`로 판정**하여 바퀴가 마지막 1~3칸 굴러가는 도중에 `StopReq = 1`이 조기 격발되는 현상을 100% 제거했습니다.
4. **늦은 `stopping` 진입 시 `-0.19 m/s²` 고착 함정 해제 (`prev_accel > stop_feather + 0.02`) + 홀드 램프 완만화 (`-0.0025/frame`) (`307--3` 해결)**:
   - `down_step` 조건에 `or prev_accel > stop_feather + 0.02`를 추가해 늦은 `stopping` 진입 시에도 목표 감속도(`-0.28 ~ -0.34`)까지 부드럽게 내려가도록 길을 열어주고, 정지 홀드 램프도 `-0.0025/frame`(`-0.25 m/s³`)으로 더욱 부드게 완화했습니다.

### 💻 v11 코드 (`v10 → v11` 차이 비교)
```diff
       casper_ev = self.CP.carFingerprint == CAR.HYUNDAI_CASPER_EV
       if self.CP.openpilotLongitudinalControl:
+        lon_ac = float(CS.cp.vl["ESP12"]["LONG_ACCEL"]) if (CS.cp is not None and "ESP12" in CS.cp.vl and "LONG_ACCEL" in CS.cp.vl["ESP12"]) else float(CS.out.aEgo)
+        eff_ac = float(min(lon_ac, CS.out.aEgo + 0.10))
         if stopping:
           esp_standstill = bool(CS.cp is not None and "TCS13" in CS.cp.vl and CS.cp.vl["TCS13"]["StandStill"] == 1)
-          real_standstill = bool(esp_standstill or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
-          lon_ac = float(CS.cp.vl["ESP12"]["LONG_ACCEL"]) if (CS.cp is not None and "ESP12" in CS.cp.vl and "LONG_ACCEL" in CS.cp.vl["ESP12"]) else float(CS.out.aEgo)
-          eff_ac = float(min(lon_ac, CS.out.aEgo + 0.10))
+          raw_standstill = bool(esp_standstill or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
+          self.standstill_count = getattr(self, "standstill_count", 0) + 1 if raw_standstill else 0
+          real_standstill = bool(self.standstill_count >= 12)
           if real_standstill or actuators.aTarget <= -1.0 or (CS.out.vEgo > 0.14 and eff_ac > 0.04) or CS.out.aEgo > 0.06:
             self.stop_req_latched = True
           if not getattr(self, "stop_req_latched", False):
             stopping = False
-            stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.11, 0.16, 0.25, 0.42], [-0.26, -0.28, -0.34, -0.42, -0.52]))
-            min_decel = float(np.interp(CS.out.vEgo, [0.06, 0.12, 0.25, 0.40], [-0.02, -0.09, -0.20, -0.30]))
+            stop_feather = float(np.interp(CS.out.vEgo, [0.05, 0.11, 0.16, 0.25, 0.42], [-0.28, -0.29, -0.34, -0.42, -0.52]))
+            min_decel = float(np.interp(CS.out.vEgo, [0.06, 0.12, 0.25, 0.40], [-0.04, -0.09, -0.20, -0.30]))
             a_boost = float(np.interp(eff_ac - min_decel, [0.0, 0.15], [0.0, -0.18]))
             target_accel = float(stop_feather + a_boost)
             prev_accel = float(getattr(self, "accel_feather_last", accel))
-            down_step = 0.005 if (CS.out.vEgo > 0.14 and eff_ac > -0.02) else 0.0
-            up_step = float(np.interp(eff_ac - min_decel, [-0.08, 0.02], [0.0032, 0.0030])) if CS.out.vEgo > 0.12 else 0.0032
+            down_step = 0.005 if ((CS.out.vEgo > 0.14 and eff_ac > -0.02) or prev_accel > stop_feather + 0.02) else 0.0
+            up_step = float(np.interp(eff_ac - min_decel, [-0.08, 0.02], [0.0032, 0.0])) if CS.out.vEgo > 0.12 else 0.0030
             accel = float(np.clip(target_accel, prev_accel - down_step, prev_accel + up_step))
             self.accel_feather_last = float(accel)
           else:
             prev_accel = float(getattr(self, "accel_feather_last", accel))
-            accel = float(max(min(accel, -0.50), prev_accel - 0.0035)) if actuators.aTarget > -1.0 else float(min(accel, -0.50))
+            accel = float(max(min(accel, -0.50), prev_accel - 0.0025)) if actuators.aTarget > -1.0 else float(min(accel, -0.50))
             self.accel_feather_last = float(accel)
         else:
           self.stop_req_latched = False
-          if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.6 and actuators.aTarget < -0.05:
-            creep_comp = float(np.interp(CS.out.vEgo, [0.25, 0.55, 1.0, 1.6], [-0.26, -0.26, -0.20, 0.0]))
+          self.standstill_count = 0
+          if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.5 and actuators.aTarget < -0.05:
+            if CS.out.vEgo < 1.05 and actuators.aTarget > -0.80 and accel < actuators.aTarget - 0.12:
+              blend = float(np.interp(CS.out.vEgo, [0.50, 1.05], [0.55, 0.0]))
+              accel = float(accel * (1.0 - blend) + (actuators.aTarget - 0.12) * blend)
+            creep_comp = float(np.interp(CS.out.vEgo, [0.22, 0.45, 0.85, 1.45], [-0.26, -0.22, -0.08, 0.0]))
             fade_by_target = float(np.interp(actuators.aTarget, [-0.20, -0.05], [1.0, 0.0]))
-            fade_by_accel = float(np.interp(accel, [-0.80, -0.30], [0.25, 1.0]))
+            fade_by_accel = float(np.interp(accel, [-0.75, -0.28], [0.20, 1.0]))
             accel = float(np.clip(accel + creep_comp * fade_by_target * fade_by_accel, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
+            prev_accel = float(getattr(self, "accel_feather_last", accel))
+            if CS.out.vEgo < 0.95 and actuators.aTarget > -0.80 and eff_ac < -0.18:
+              accel = float(max(accel, prev_accel))
           self.accel_feather_last = float(accel)
       if self.frame % 2 == 0 and self.CP.openpilotLongitudinalControl:
```
```diff
       # [위치 2] HyundaiJerk.make_jerk() 내부
       else:
         self.jerk_u = min(max(self.jerk_u_min, self.jerk * 2.0), jerk_max_u)
         self.jerk_l = min(max(1.0, -self.jerk * 4.0), jerk_max_l)
-        if CS.out.vEgo < 1.4:
-          self.jerk_u = max(self.jerk_u, float(np.interp(CS.out.vEgo, [0.5, 1.4], [2.0, 0.8])))
+        if CS.out.vEgo < 0.65:
+          self.jerk_u = max(self.jerk_u, float(np.interp(CS.out.vEgo, [0.05, 0.08, 0.14, 0.45, 0.65], [0.7, 0.9, 1.8, 1.8, 0.8])))
         self.cb_upper = 0.0
         self.cb_lower = 0.0
```

### 📈 v11 주행 로그(`log/20261024/정차` 4건 전수) 100Hz 분석 결과 및 새로 발견된 현상
- **완벽히 해결된 점**: 4건 모두(`30a--14`, `30a--35`, `30a--48`, `30d--6`) 최종 정지 순간(`0.3 → 0.0 km/h`)의 충격이 **`ΔpitchR = 0.08 ~ 0.17 deg/s` (100% 무충격)** 로 완전히 사라짐 (`StandStill` 12프레임 디바운스 필터 + `-0.0025/frame` 홀드 램프 + `jU = 0.7` 효과 입증).
- **새로 발생한 문제 (`3.25 → 1.60 km/h` 브레이크가 살짝 풀렸다가 다시 잡히는 현상 — 4건 전수 발생)**:
  1. **`3.25 → 2.34 km/h` 브레이크 풀림(Release Hole, `30a--14`의 `20.24s`)**:
     - `3.25 km/h`(`0.90 m/s`)에서 니로 EV 회생제동이 꺼지는 순간, `v11`의 `[0.50, 1.05]` `PID Blend`와 너무 약해진 `creep_comp`(`0.85 m/s`에서 `-0.08 m/s²`)가 겹치면서 목표 명령 `aReq`가 `-0.89 → -0.63 m/s²`로 가파르게 상승(`daReq/dt > 0`).
     - 동시에 `vEgo >= 0.65 m/s`(`2.34 km/h`) 구간에서 `jerk_u`(`0.5 ~ 0.7`)와 `jerk_l`(`1.0`)이 낮게 묶여 있어, 회생제동이 빠진 자리를 유압 브레이크가 채우지 못하고 **`lonAc`가 `-0.66 → -0.25 m/s²`(`30a--14`), `-0.89 → -0.34`(`30a--35`), `+0.05 ~ 0.00 m/s²` 0.7초 활주(`30a--48`), `-1.55 → -0.92`(`30d--6`)로 푹 풀리며 차체가 들림(`pitchR = +0.26 ~ +0.58 deg/s`)**.
  2. **`2.34 → 1.60 km/h` 브레이크 재잡힘(Re-Grab, `30a--14`의 `20.95s`)**:
     - `2.34 km/h`(`0.65 m/s`) 통과 즉시 `jerk_u`가 `0.7 → 1.8`로 급상승하고 `creep_comp`가 `-0.08 → -0.22`로 깊어지면서 뒤늦게 유압이 펌핑되었고, 이어서 `1.84 km/h` `stopping` 진입 시 `min_decel = -0.30` 대비 감속 부족으로 `up_step = 0.0`(감압 동결) + `a_boost = -0.11`이 걸려 **`lonAc`가 다시 `-0.43 ~ -1.46 m/s²`로 콱 잡히며 차체가 앞으로 숙여짐(`pitchR = -0.10 ~ -0.27 deg/s`)**.

---

---

## 🏆 [v12] `v11` 실차 19건 진단 기반 개선 완성본 (재출발 `StopReq` 오점등 · `a_boost` 동결 · `3.3→2.2 km/h` 출렁임 개선)

### 🎯 무엇을 바꿨나? (`v11 → v12` · 원래 3대 목표 100% 보존)
- 기존 `v13 ~ v15`를 제거하고, `192.168.1.124` 실주행 로그(`000003ec ~ 000003f2`, 순수 자율 정차 **19건** + 재출발 오점등 **3건**) 분석 결과를 `v11` 기준선에 직접 반영해 새로 구성했습니다.
- **보존**: ① 전 속도 `cb_upper = cb_lower = 0.0` (감속 초반 밀림 제거), ② 저속 `creep_comp` 크립 상쇄, ③ `v11` `0 km/h` 무충격 정차(`StandStill` `12프레임` 디바운스 + `stop_feather -0.28` + `-0.0025/frame` 소프트 홀드).
1. **재출발 중 `StopReq=1` 오점등 차단 & `SR=0` 고착 방지 (`12-21 ~ 12-26` 실주행 수정 반영)**:
   - `is_launching = (aTarget > 0.02) or (tqi_scc >= 6.5) or (aEgo > 0.20) or ((not esp_ss) and accel >= -0.02)` + `accel_latch_count >= 12` 디바운스 + `SR=1` 해제 가드(`(not esp_ss and vEgo > 0.10 and aEgo > 0.15)` / `aEgo > 0.25` / `tqi_scc >= 7.0`) + `stopping`/`pid` 복귀 슬루(`-0.025/frame`) + `LongCtrlState.off` 초기화.
2. **`stopping` 내 `a_boost` 동결(`8/19건`) · `pre-SR` 강제 감압 · `creep_comp` 과보정(`18/19건`) 완화 (`VEgoStopping = 10` 고정 대응)**:
   - `eff_ac = min(lon_ac, CS.out.aEgo + 0.03)` + `down_cond = (eff_ac > min_decel + 0.02) or (CS.out.aEgo > min_decel + 0.04)` (`prev_accel > stop_feather + 0.02` 제거) + `esp_ss` 시 `a_boost = 0.0` 동결.
   - `fade_by_target`을 `[-0.30, -0.05]`로 완화해 약한 감속에서의 이중 감속 방지.
3. **`3.3 → 2.2 km/h` 전환 연속화 및 하드 래치/계단 제거**:
   - PID 블렌드를 `1.50 → 1.05 m/s`(`0.0 → 0.35`, `0.50~1.05` 평탄)로 앞당기고 `t_fade = interp(aTarget, [-1.05, -0.80], [0.0, 1.0])` 적용.
   - `creep_comp`: `[0.22, 0.45, 0.90, 1.45] → [-0.22, -0.20, -0.15, 0.0]`.
   - `eff_ac < -0.18` 하드 `max(accel, prev_accel)` 제거 → `w = interp(vEgo, [0.95, 1.15], [1.0, 0.0]) * t_fade` 연속 양방향 레이트 리미터(`up_step: 0.0012~0.0045`, `down_step: 0.0045/0.0120`).
   - `apply_jerk`: `vEgo < 1.15 m/s` 7점 연속 `jerk_u`(`[0.7, 0.9, 1.6, 1.6, 1.3, 1.1, 0.8]`) + `jerk_l` 보조(`0.72~0.95 m/s`에서 `1.25`).
4. **방어 코드 보강**: `ESP12.LONG_ACCEL`, `TCS13.StandStill`, `TCS13.TQI_SCC` 키 존재 검사 및 미사용 `DCEnable` 조회 제거.

### 📊 검증 요약 (`19건` 리플레이 + 경계 케이스)
- 재출발 `StopReq=1` 오점등 (`3ec--8/9/11`): `3건` → **`0건`** (10ms 절벽 `-0.35 → -0.025 이내`)
- 경계 점프: `aTarget -0.75→-0.81`: `-0.8695 → -0.0467` / `vEgo 0.96→0.94`: `+0.3879 → +0.0165`
- `a_boost` 동결: `v=0.11, aEgo=+0.05`: `-0.2900 → -0.4480` / `v=0.40, eff_ac=-0.15`: `-0.5200 → -0.6700`
- `creep_comp` 과보정: `1,076 → 634 프레임` (`-41%`) / `aTarget=-0.20`: `-0.4600 → -0.2120`

5. **최종 정차 3중 충격 분리 2가지 옵션 (`v12a` / `v12b`, 별칭 `v12 → v12a`)**:
   - 19건 `StopReq=1` 전후 분석(`post-SR` 반동 `16/19건`, `tqi` 즉시 컷 그룹 1 `maxJk 4.2 m/s³` vs 그룹 2 `2.85 m/s³`, `corr(aEgo@SR, ΔdevAx)=-0.53`) 근거 반영.
   - **`v12a` (기본)**: `StandStill` `12프레임(0.12s)` + `StopReq=1` 후 `28프레임(0.28s)` 평탄 대기 + `-0.0018/frame`
   - **`v12b`**: `StandStill` `16프레임(0.16s)` + `StopReq=1` 후 `28프레임(0.28s)` 평탄 대기 + `-0.0018/frame`

### ⚡ 원라인(One-Line) SSH 즉시 패치 명령어 (`v12a` / `v12b` 방법 B)
```bash
if [ -d /data/op_can_creepfix/.git ]; then git -C /data/op_can_creepfix pull --ff-only; else git clone --depth 1 https://github.com/GRT47/op_can_creepfix.git /data/op_can_creepfix; fi && python3 /data/op_can_creepfix/install.py v12a
```
```bash
if [ -d /data/op_can_creepfix/.git ]; then git -C /data/op_can_creepfix pull --ff-only; else git clone --depth 1 https://github.com/GRT47/op_can_creepfix.git /data/op_can_creepfix; fi && python3 /data/op_can_creepfix/install.py v12b
```

### 🔍 패치 적용 확인 (Verification) 원라인 명령어
```bash
if [ ! -d /data/op_can_creepfix/.git ]; then git clone -q --depth 1 https://github.com/GRT47/op_can_creepfix.git /data/op_can_creepfix; fi && python3 /data/op_can_creepfix/install.py --verify
```
