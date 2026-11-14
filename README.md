# CarrotPilot 구형 CAN 감속 지연 · 무진동 크립 · 정차 패치 (`v11 ~ v15` · 방법 B)

기아 니로 EV(구형 CAN, Camera SCC 배선 개조, openpilot 롱컨트롤) 주행 로그 100Hz 실측을 기반으로 설계한 `creep_fix.py` 독립 모듈(**방법 B**) 배포 저장소입니다.

- `carcontroller.py`에는 브랜치 불문 **불변 3줄 최소 훅(`+3 / -2`)** 만 삽입하여 최신 `carrot-wip` 업데이트 시에도 `pos1 not found` 오류 없이 동작합니다.
- 모든 제어 로직(`v15 ~ v11`)은 `creep_fix.py` 모듈에 통합되어 있으며, 최초 1회 clone 후에는 오프라인에서도 버전 전환·검증·원상복구가 가능합니다.

---

## ⚡ 1줄 SSH 설치 / 업데이트 및 적용 (`v15` 기본 추천)

```bash
if [ -d /data/op_can_creepfix/.git ]; then git -C /data/op_can_creepfix pull --ff-only; else git clone --depth 1 https://github.com/GRT47/op_can_creepfix.git /data/op_can_creepfix; fi && python3 /data/op_can_creepfix/install.py v15
```

- 다른 버전을 적용하려면 맨 끝의 `v15`만 **`v14` / `v13` / `v12` / `v11`** 로 바꿔 실행하세요.
- 적용 후 기기 재부팅:

```bash
sudo reboot
```

---

## 🔄 오프라인 즉시 버전 전환 · 적용 확인 · 원상복구

최초 1회 `/data/op_can_creepfix`를 clone한 뒤에는 인터넷 없이도 아래 명령어로 즉시 관리할 수 있습니다.

- **오프라인 버전 즉시 전환** (`carcontroller.py` 훅 유지, `--no-reset`):
  ```bash
  python3 /data/op_can_creepfix/install.py v14 --no-reset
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
| `creep_fix.py` | `v11 ~ v15` 통합 제어 모듈 (`apply_accel`, `apply_jerk`, `ACTIVE_VERSION`) |
| `install.py` | 방법 B 설치·버전 전환·검증(`--verify`)·원상복구(`--rollback`) CLI |
| `index.html` | 인터랙티브 웹 패치 가이드 및 버전별 명령어 생성기 |
| `changelog.html` | 순정 → `v15` 버전별 100Hz 분석 및 진화 리포트 |
| `chanege_log/` | `v1.md ~ v15.md` 및 `CHANGELOG.md` 상세 기술 문서 |
