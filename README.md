# CarrotPilot 구형 CAN 감속 지연 · 무진동 크립 · 정차 패치 (`v12a / v12b / v11` · 방법 B)

기아 니로 EV(구형 CAN, Camera SCC 배선 개조, openpilot 롱컨트롤) 주행 로그 100Hz 실측을 기반으로 설계한 `creep_fix.py` 독립 모듈(**방법 B**) 배포 저장소입니다.

- `v11` 기준선에 최근 19건 자율 정차 진단 결과를 반영한 **`v12`**에, 최종 정차 3중 충격(`StopReq` 락업 · `tqi: 5.9%→0%` · `dc: 1→0` · 홀드 증압 램프) 분리를 위한 **2가지 옵션(`v12a`, `v12b`)**을 제공합니다.
  - **`v12a`** (기본값, 별칭 `v12`): `StandStill` 디바운스 **`12프레임(0.12s)`** + `StopReq=1` 후 **`28프레임(0.28s)` 평탄 대기** + **`-0.0018/frame`** 완만 램프
  - **`v12b`**: `StandStill` 디바운스 **`16프레임(0.16s)`** + `StopReq=1` 후 **`28프레임(0.28s)` 평탄 대기** + **`-0.0018/frame`** 완만 램프
- 원래 3대 목표(**① 전 속도 `ComfortBand = 0.0`**, **② 저속 모터 크립 상쇄**, **③ `v11` 무충격 최종 정차**)를 그대로 유지합니다.
- `carcontroller.py`에는 브랜치 불문 **불변 3줄 최소 훅(`+3 / -2`)** 만 삽입하여 최신 `carrot-wip` 업데이트 시에도 `pos1 not found` 오류 없이 동작합니다.

---

## ⚡ 1줄 SSH 설치 / 업데이트 및 적용 (`v12a` 기본 / `v12b` / `v11`)

- **`v12a` (12f 디바운스 + 0.28s 평탄 대기 + `-0.0018/f`)**:
```bash
if [ -d /data/op_can_creepfix/.git ]; then git -C /data/op_can_creepfix pull --ff-only; else git clone --depth 1 https://github.com/GRT47/op_can_creepfix.git /data/op_can_creepfix; fi && python3 /data/op_can_creepfix/install.py v12a
```

- **`v12b` (16f 디바운스 + 0.28s 평탄 대기 + `-0.0018/f`)**:
```bash
if [ -d /data/op_can_creepfix/.git ]; then git -C /data/op_can_creepfix pull --ff-only; else git clone --depth 1 https://github.com/GRT47/op_can_creepfix.git /data/op_can_creepfix; fi && python3 /data/op_can_creepfix/install.py v12b
```

- 기존 `v11`을 적용하려면 맨 끝 인자를 **`v11`** 로 바꿔 실행하세요. 적용 후 재부팅: `sudo reboot`

---

## 🔄 오프라인 즉시 버전 전환 · 적용 확인 · 원상복구

최초 1회 `/data/op_can_creepfix`를 clone한 뒤에는 인터넷 없이도 즉시 옵션을 전환할 수 있습니다.

- **오프라인 버전 즉시 전환** (`v12a` / `v12b` / `v11`, `--no-reset`):
  ```bash
  python3 /data/op_can_creepfix/install.py v12b --no-reset
  ```
- **현재 적용 상태 / 문법 / 재부팅 반영 확인 (`--verify`)**:
  ```bash
  if [ ! -d /data/op_can_creepfix/.git ]; then git clone -q --depth 1 https://github.com/GRT47/op_can_creepfix.git /data/op_can_creepfix; fi && python3 /data/op_can_creepfix/install.py --verify
  ```
- **순정 상태로 원상복구 (`--rollback`)**:
  ```bash
  if [ -f /data/op_can_creepfix/install.py ]; then python3 /data/op_can_creepfix/install.py --rollback; else cd /data/openpilot/opendbc_repo/opendbc/car/hyundai && git checkout -- carcontroller.py && rm -f creep_fix.py carcontroller.py.bak && echo "✅ 순정 상태로 원상복구 완료!"; fi
  ```

---

## 📁 저장소 파일 구성

| 파일 / 디렉토리 | 설명 |
| :--- | :--- |
| `creep_fix.py` | `v12a / v12b / v11` 통합 제어 모듈 (`v12` → `v12a` 별칭) |
| `install.py` | 방법 B 설치·버전 전환·검증(`--verify`)·원상복구(`--rollback`) CLI |
| `index.html` | 인터랙티브 웹 패치 가이드 및 버전별 명령어 생성기 |
| `changelog.html` | 순정 → `v12` 버전별 100Hz 분석 및 진화 리포트 |
| `chanege_log/` | `v1.md ~ v12.md` 및 `CHANGELOG.md` 상세 기술 문서 |
