#!/usr/bin/env python3
"""Installer, verifier, and rollback helper for Method B Hyundai creep_fix."""

import argparse
import ast
import pathlib
import py_compile
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True

VALID_VERSIONS = ("v15", "v14", "v13", "v12", "v11")

VERSION_LABELS = {
  "v15": "v15 가속→급감속 3단계 소프트 램프인 + v14 저속 리무진 정차 완성본",
  "v14": "v14 5.2~2.0km/h 선제 감압 + 유압 재결합 이질감 원천 억제 완성본",
  "v13": "v13 310--3 골든 엔벨로프 + 급제동 보호 + 조기 페더링(구)",
  "v12": "v12 양방향 레이트 제어(구)",
  "v11": "v11 정지충격 100% 소멸(구)",
}

SHORT_LABELS = {
  "v15": "방법 B v15 가속→급감속 3단계 램프인 + v14 저속 리무진 정차 완성본",
  "v14": "방법 B v14 선제 감압·유압 재결합 억제",
  "v13": "방법 B v13 310--3 골든 엔벨로프",
  "v12": "방법 B v12 양방향레이트",
  "v11": "방법 B v11 정지충격소멸",
}

DEFAULT_TARGET_DIR = "/data/openpilot/opendbc_repo/opendbc/car/hyundai"


def _is_git_worktree(target_dir: pathlib.Path) -> bool:
  res = subprocess.run(
    ["git", "-C", str(target_dir), "rev-parse", "--is-inside-work-tree"],
    capture_output=True,
    text=True,
    encoding="utf-8",
  )
  return res.returncode == 0 and res.stdout.strip() == "true"


def _normalize_version(raw: str) -> str:
  ver = raw.strip().lower()
  if ver.isdigit():
    ver = f"v{ver}"
  if ver not in VALID_VERSIONS:
    raise SystemExit(f"❌ 지원하지 않는 버전입니다: {raw!r} (지원 목록: {', '.join(VALID_VERSIONS)})")
  return ver


def _apply_hook(source: str) -> str:
  s = source.replace("\r\n", "\n")

  h1 = "from opendbc.car.hyundai import creep_fix"
  if h1 not in s:
    if "hyundaicanfd, hyundaican" in s:
      s = re.sub(
        r"(from opendbc\.car\.hyundai import hyundaicanfd, hyundaican\n)",
        r"\1" + h1 + "\n",
        s,
        count=1,
      )
    else:
      s = re.sub(r"(import numpy as np\n)", r"\1" + h1 + "\n", s, count=1)

  h2 = "      accel, stopping = creep_fix.apply_accel(self, CS, accel, stopping, actuators)"
  if "creep_fix.apply_accel" not in s:
    if "casper_ev = self.CP.carFingerprint" in s:
      s = re.sub(
        r"(      casper_ev = self\.CP\.carFingerprint == CAR\.HYUNDAI_CASPER_EV\n)",
        r"\1" + h2 + "\n",
        s,
        count=1,
      )
    else:
      s = re.sub(
        r"(      if self\.frame % 2 == 0 and self\.CP\.openpilotLongitudinalControl)",
        h2 + "\n" + r"\1",
        s,
        count=1,
      )

  h3 = "        creep_fix.apply_jerk(self, CP, CS, accel, actuators, jerk_max_l)"
  if "creep_fix.apply_jerk" not in s:
    s = re.sub(
      r"(        self\.jerk_l = min\(max\(1\.0, -self\.jerk \* 4\.0\), jerk_max_l\)\n)"
      r"        self\.cb_upper = [^\n]+\n"
      r"        self\.cb_lower = [^\n]+",
      r"\1" + h3,
      s,
      count=1,
    )

  assert all(k in s for k in (h1, "creep_fix.apply_accel", "creep_fix.apply_jerk")), "hook missing"
  ast.parse(s)
  return s


def _write_lf(path: pathlib.Path, content: str) -> None:
  with open(path, "w", encoding="utf-8", newline="\n") as f:
    f.write(content)


def cmd_apply(target_dir: pathlib.Path, ver: str, no_reset: bool) -> None:
  cc_path = target_dir / "carcontroller.py"
  if not cc_path.exists():
    raise SystemExit(f"❌ 대상 파일을 찾을 수 없습니다: {cc_path}")

  src_creep_fix = pathlib.Path(__file__).resolve().parent / "creep_fix.py"
  if not src_creep_fix.exists():
    raise SystemExit(f"❌ 모듈 파일을 찾을 수 없습니다: {src_creep_fix}")

  in_git = _is_git_worktree(target_dir)
  if not no_reset:
    if in_git:
      subprocess.run(["git", "-C", str(target_dir), "checkout", "--", "carcontroller.py"], check=True)
    shutil.copyfile(cc_path, target_dir / "carcontroller.py.bak")

  raw = src_creep_fix.read_text(encoding="utf-8").replace("\r\n", "\n")
  raw, n_subs = re.subn(r'ACTIVE_VERSION = "[^"\n]+"', f'ACTIVE_VERSION = "{ver}"', raw, count=1)
  assert n_subs == 1 and f'ACTIVE_VERSION = "{ver}"' in raw, "Failed to set ACTIVE_VERSION in creep_fix.py"
  ast.parse(raw)
  dst_creep_fix = target_dir / "creep_fix.py"
  _write_lf(dst_creep_fix, raw)

  orig_cc = cc_path.read_text(encoding="utf-8").replace("\r\n", "\n")
  patched_cc = _apply_hook(orig_cc)
  if patched_cc != orig_cc:
    _write_lf(cc_path, patched_cc)

  py_compile.compile(str(cc_path), doraise=True)
  py_compile.compile(str(dst_creep_fix), doraise=True)

  if not no_reset and in_git:
    diff_res = subprocess.run(
      ["git", "-C", str(target_dir), "diff", "carcontroller.py"],
      capture_output=True,
      text=True,
      encoding="utf-8",
      check=True,
    )
    if diff_res.stdout:
      print(diff_res.stdout.rstrip())

  print(f"✅ 방법 B 통합 패치({VERSION_LABELS[ver]}) 및 문법 검사 완료! [ACTIVE_VERSION={ver}] 이제 sudo reboot 만 입력하시면 됩니다.")


def _check_reboot(uptime_path: pathlib.Path, mtime: float, applied: bool, desc: str, is_method_b: bool) -> None:
  if not uptime_path.exists():
    print("ℹ️ [3/3] 재부팅 확인 생략 (비리눅스 환경)")
    return
  bt = time.time() - float(uptime_path.read_text(encoding="utf-8").split()[0])
  if is_method_b:
    msg = (
      f"✅ [3/3] 재부팅 반영: 완료 (현재 {desc} 모드로 실주행 프로세스 작동 중!)"
      if bt > mtime
      else "⚠️ [3/3] 재부팅 필요: 패치 후 아직 재부팅되지 않았습니다 (sudo reboot 입력 필요)"
    )
  else:
    if not applied:
      msg = "ℹ️ [3/3] 패치 전 상태입니다"
    elif bt > mtime:
      msg = f"✅ [3/3] 재부팅 반영: 완료 ({desc})"
    else:
      msg = "⚠️ [3/3] 재부팅 필요 (sudo reboot 입력 필요)"
  print(msg)


def cmd_verify(target_dir: pathlib.Path, uptime_file: str) -> None:
  p = target_dir / "carcontroller.py"
  cp = target_dir / "creep_fix.py"
  if not p.exists():
    raise SystemExit(f"❌ 대상 파일을 찾을 수 없습니다: {p}")

  s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
  uptime_path = pathlib.Path(uptime_file)
  has_b = cp.exists() and all(k in s for k in ("creep_fix", "creep_fix.apply_accel", "creep_fix.apply_jerk"))

  if has_b:
    cs = cp.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.search(r'ACTIVE_VERSION\s*=\s*"(v\d+)"', cs)
    ver = m.group(1) if m else "unknown"
    desc = SHORT_LABELS.get(ver, f"방법 B {ver}")
    print(f"✅ [1/3] 통합 패치({desc}): 적용됨 -> ACTIVE_VERSION = {ver}")
    py_compile.compile(str(p), doraise=True)
    py_compile.compile(str(cp), doraise=True)
    print("✅ [2/3] 문법 검사: carcontroller.py + creep_fix.py 정상 통과")
    mt = max(p.stat().st_mtime, cp.stat().st_mtime)
    _check_reboot(uptime_path, mt, True, desc, True)
    return

  matched = [line.strip() for line in s.splitlines() if "dc_engage_frames =" in line or "hyd_env =" in line or "creep_comp =" in line]
  is_v15 = "dc_engage_frames" in s and "dc_jerk_cap" in s
  is_v14 = (not is_v15) and "in_handoff =" in s and "dc_active =" in s and "up_lim = max(base_up_lim, 0.0110)" in s
  is_v13 = (not is_v15) and (not is_v14) and "hyd_env =" in s and "crawl_guard =" in s and "decel_boost =" in s
  is_v12 = (not is_v15) and (not is_v14) and (not is_v13) and "[-0.25, -0.22, -0.18, 0.0]" in s and "standstill_count >= 12" in s
  is_v11 = (not is_v15) and (not is_v14) and (not is_v13) and (not is_v12) and "standstill_count >= 12" in s and "[-0.28, -0.29, -0.34, -0.42, -0.52]" in s
  ok = is_v15 or is_v14 or is_v13 or is_v12 or is_v11 or bool(matched)

  if is_v15:
    desc = "방법 A(구) v15"
  elif is_v14:
    desc = "방법 A(구) v14"
  elif is_v13:
    desc = "방법 A(구) v13"
  elif is_v12:
    desc = "방법 A(구) v12"
  elif is_v11:
    desc = "방법 A(구) v11"
  elif matched:
    desc = "구버전 패치"
  else:
    desc = "미적용"

  print(f"✅ [1/3] 통합 패치({desc}): 적용됨 -> {matched[-1]}" if ok else "❌ [1/3] 통합 패치: 미적용 상태")
  py_compile.compile(str(p), doraise=True)
  print("✅ [2/3] 문법 검사: 정상 통과")
  _check_reboot(uptime_path, p.stat().st_mtime, ok, desc, False)


def cmd_rollback(target_dir: pathlib.Path) -> None:
  p = target_dir / "carcontroller.py"
  if not p.exists():
    raise SystemExit(f"❌ 대상 파일을 찾을 수 없습니다: {p}")

  bak = target_dir / "carcontroller.py.bak"
  if _is_git_worktree(target_dir):
    subprocess.run(["git", "-C", str(target_dir), "checkout", "--", "carcontroller.py"], check=True)
  elif bak.exists():
    shutil.copyfile(bak, p)

  (target_dir / "creep_fix.py").unlink(missing_ok=True)
  bak.unlink(missing_ok=True)
  pycache = target_dir / "__pycache__"
  if pycache.is_dir():
    for pyc in pycache.glob("creep_fix*.pyc"):
      pyc.unlink(missing_ok=True)

  py_compile.compile(str(p), doraise=True)
  print("✅ 순정 상태로 원상복구 완료! (carcontroller.py 복원 및 creep_fix.py 제거됨 · sudo reboot 입력 시 반영)")


def main() -> None:
  parser = argparse.ArgumentParser(description="CarrotPilot Hyundai creep_fix (Method B) installer")
  parser.add_argument("version", nargs="?", default="v15", help="Patch version to activate (v15, v14, v13, v12, v11)")
  parser.add_argument("--verify", action="store_true", help="Verify installed creep_fix / carcontroller status")
  parser.add_argument("--rollback", action="store_true", help="Restore carcontroller.py and remove creep_fix.py")
  parser.add_argument("--no-reset", action="store_true", help="Skip git checkout reset, .bak backup, and git diff output")
  parser.add_argument("--target-dir", default=DEFAULT_TARGET_DIR, help="Path to opendbc car/hyundai directory")
  parser.add_argument("--uptime-file", default="/proc/uptime", help="Path to uptime file for reboot verification")
  args = parser.parse_args()

  if args.verify and args.rollback:
    parser.error("--verify and --rollback cannot be used together")

  target_dir = pathlib.Path(args.target_dir)
  if args.verify:
    cmd_verify(target_dir, args.uptime_file)
  elif args.rollback:
    cmd_rollback(target_dir)
  else:
    ver = _normalize_version(args.version)
    cmd_apply(target_dir, ver, args.no_reset)


if __name__ == "__main__":
  main()
