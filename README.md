# CarrotPilot 구형 CAN 감속 지연 · 무진동 크립 · 정차 패치 (`v12a / v12b / v11` · 방법 B)

기아 니로 EV(구형 CAN, Camera SCC 배선 개조, openpilot 롱컨트롤) 주행 로그 100Hz 실측을 기반으로 설계한 `creep_fix.py` 독립 모듈(**방법 B**) 배포 저장소입니다.

- `v11` 기준선에 최근 19건 자율 정차 진단 결과를 반영한 **`v12`**에, 최종 정차 3중 충격 분리(`v12a`/`v12b`)와 **실주행(`12-21 ~ 12-26`) 진단에서 확인된 `StopReq=0` 고착 / 오작동 `SR=1` / `pre-SR` 급감압 수정**을 통합했습니다.
  - **`v12a`** (기본값, 별칭 `v12`): `StandStill` 디바운스 **`12프레임(0.12s)`** + `StopReq=1` 후 **`28프레임(0.28s)` 평탄 대기** + **`-0.0018/frame`** 완만 램프
  - **`v12b`**: `StandStill` 디바운스 **`16프레임(0.16s)`** + `StopReq=1` 후 **`28프레임(0.28s)` 평탄 대기** + **`-0.0018/frame`** 완만 램프
  - **필수 기기 설정**: **`VEgoStopping = 10` 고정** (상향 시 정체 구간 승차감 저하) · `StoppingAccel = -50`
- 원래 3대 목표(**① 전 속도 `ComfortBand = 0.0`**, **② 저속 모터 크립 상쇄**, **③ `v11` 무충격 최종 정차**)를 그대로 유지합니다.
- `carcontroller.py`에는 브랜치 불문 **불변 3줄 최소 훅(`+3 / -2`)** 만 삽입하여 최신 `carrot-wip` 업데이트 시에도 `pos1 not found` 오류 없이 동작합니다.

### 최근 실주행 진단 기반 추가 수정 (`v12a` / `v12b` 공통)
1. **`is_launching` & `SR=1` 해제 가드**: 정차 완료 시 `aTarget`이 `-0.02 → 0.00`으로 수렴해도 `StopReq=1`을 막지 않도록 `aTarget > 0.02` (및 `not esp_ss`일 때만 `accel >= -0.02`)로 조정하고, 래치 후 재출발(`not esp_ss and vEgo > 0.10 and aEgo > 0.15`, `aEgo > 0.25`, 또는 `tqi_scc >= 7.0`) 시 즉시 해제합니다.
2. **`pre-SR` 강제 감압 제거 (`VEgoStopping = 10` 대응)**: `down_cond`에서 무조건 `-0.28`까지 끌어내리던 `prev_accel > stop_feather + 0.02`를 제거해 실제 감속 부족 시에만 증압하고, `esp_ss == True`일 때는 `a_boost` 추가 감압을 동결합니다.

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

## 🌐 Git 저장소 단독 웹서버 구동 (적용값 · 명령어 · 원본 파일 복사 페이지)

외부 빌드나 CDN 없이 이 저장소만으로 웹서버를 띄워 브라우저에서 버전별 SSH 명령어, 핵심 적용값(JSON), 선택 버전이 반영된 `creep_fix.py` / `install.py` / 3줄 훅을 바로 복사할 수 있습니다. (LAN `http://<IP>:8000` 환경에서도 클립보드 fallback 자동 동작, `.git` 등 숨김 경로 차단)

```bash
python3 serve.py
```

표준 모듈만으로 띄우려면:

```bash
python3 -m http.server 8000
```

---

## 📁 저장소 파일 구성

| 파일 / 디렉토리 | 설명 |
| :--- | :--- |
| `creep_fix.py` | `v12a / v12b / v11` 통합 제어 모듈 (`v12` → `v12a` 별칭) |
| `install.py` | 방법 B 설치·버전 전환·검증(`--verify`)·원상복구(`--rollback`) CLI |
| `serve.py` | 저장소 단독 실행용 정적 웹서버 (LAN IP 출력, UTF-8, `.git` 차단) |
| `index.html` | 인터랙티브 웹 패치 가이드 · 적용값/원본 파일 복사 UI |
| `changelog.html` | 순정 → `v12` 버전별 100Hz 분석 및 진화 리포트 |
| `chanege_log/` | `v1.md ~ v12.md` 및 `CHANGELOG.md` 상세 기술 문서 |
