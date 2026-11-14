"""Hyundai longitudinal creep, braking, and stop-feathering module (Method B)."""

import numpy as np
from opendbc.car import structs
from opendbc.car.hyundai.values import CarControllerParams

LongCtrlState = structs.CarControl.Actuators.LongControlState

ACTIVE_VERSION = "v15"

VERSION_LABELS = {
  "v15": "v15 3-stage ramp-in + v14 low-speed limo stop",
  "v14": "v14 preemptive pressure relief + hydraulic handoff",
  "v13": "v13 310--3 golden envelope + early feather",
  "v12": "v12 bidirectional rate control + 7-pt jerk",
  "v11": "v11 stop-shock elimination",
}

_V14_T = {
  "eff_off": 0.03, "dc_ramp": False, "whl": "can", "latch_var": "stop_hold_count",
  "sf": ([0.05, 0.14, 0.20, 0.28, 0.42], [-0.28, -0.29, -0.34, -0.39, -0.43]),
  "md": ([0.06, 0.14, 0.25, 0.42], [-0.04, -0.08, -0.14, -0.20]),
  "ab": ([0.02, 0.16], [0.0, -0.10]), "us": ([-0.06, 0.04], [0.0038, 0.0015]),
  "us_v": 0.12, "us_def": 0.0035, "bv": None, "ba": -1.05, "bo": 0.06,
  "bl": ([0.50, 1.45], [0.80, 0.0]),
  "cr": ([0.14, 0.28, 0.50, 0.92, 1.45], [-0.17, -0.22, -0.22, -0.18, 0.0]),
  "fa": ([-0.52, -0.26], [0.0, 1.0]), "hyd": "v14", "rate": "v14",
  "db": "smooth", "jv": 1.45,
  "ju": ([0.05, 0.08, 0.14, 0.38, 0.65, 1.10, 1.45], [0.7, 0.9, 1.8, 1.8, 1.5, 1.5, 0.9]),
  "jl": ([0.65, 0.85, 1.00, 1.15], [1.0, 1.2, 1.2, 1.0]),
}

_CFGS = {
  "v15": {**_V14_T, "dc_ramp": True},
  "v14": _V14_T,
  "v13": {
    "eff_off": 0.03, "dc_ramp": False, "whl": "ws", "latch_var": "stop_latch_frames",
    "sf": ([0.05, 0.14, 0.20, 0.28, 0.42], [-0.28, -0.29, -0.34, -0.39, -0.44]),
    "md": ([0.06, 0.14, 0.25, 0.42], [-0.03, -0.07, -0.13, -0.18]),
    "ab": ([0.02, 0.15], [0.0, -0.08]), "us": ([-0.06, 0.04], [0.0036, 0.0016]),
    "us_v": 0.14, "us_def": 0.0036, "bv": None, "ba": -0.80, "bo": 0.10,
    "bl": ([0.50, 1.25], [0.65, 0.0]),
    "cr": ([0.22, 0.50, 0.92, 1.45], [-0.24, -0.20, -0.18, 0.0]),
    "fa": ([-0.80, -0.30], [0.25, 1.0]), "hyd": "v13", "rate": "v13",
    "up": ([-0.06, 0.08], [0.0038, 0.0022]), "up_def": 0.0038,
    "db": "step", "jv": 1.15,
    "ju": ([0.05, 0.08, 0.14, 0.38, 0.65, 0.92, 1.15], [0.7, 0.9, 1.8, 1.8, 1.4, 1.2, 0.8]),
    "jl": ([0.65, 0.85, 1.00, 1.15], [1.0, 1.2, 1.2, 1.0]),
  },
  "v12": {
    "eff_off": 0.03, "dc_ramp": False, "whl": None, "latch_var": None,
    "sf": ([0.05, 0.11, 0.16, 0.25, 0.42], [-0.28, -0.29, -0.34, -0.42, -0.52]),
    "md": ([0.06, 0.12, 0.25, 0.42], [-0.04, -0.08, -0.14, -0.20]),
    "ab": ([0.0, 0.15], [0.0, -0.10]), "us": ([-0.06, 0.04], [0.0032, 0.0010]),
    "us_v": 0.12, "us_def": 0.0030, "bv": None, "ba": -0.80, "bo": 0.14,
    "bl": ([1.05, 1.50], [0.30, 0.0]),
    "cr": ([0.22, 0.50, 0.92, 1.45], [-0.25, -0.22, -0.18, 0.0]),
    "fa": ([-0.80, -0.30], [0.25, 1.0]), "hyd": None, "rate": "v12",
    "up": ([-0.05, 0.10], [0.0035, 0.0008]), "up_def": 0.0040,
    "db": None, "jv": 1.15,
    "ju": ([0.05, 0.08, 0.14, 0.38, 0.60, 0.92, 1.15], [0.7, 0.9, 1.6, 1.6, 1.3, 1.2, 0.8]),
    "jl": ([0.55, 0.75, 0.95, 1.15], [1.0, 1.3, 1.3, 1.0]),
  },
  "v11": {
    "eff_off": 0.10, "dc_ramp": False, "whl": None, "latch_var": None,
    "sf": ([0.05, 0.11, 0.16, 0.25, 0.42], [-0.28, -0.29, -0.34, -0.42, -0.52]),
    "md": ([0.06, 0.12, 0.25, 0.40], [-0.04, -0.09, -0.20, -0.30]),
    "ab": ([0.0, 0.15], [0.0, -0.18]), "us": ([-0.08, 0.02], [0.0032, 0.0]),
    "us_v": 0.12, "us_def": 0.0030, "bv": 1.05, "ba": -0.80, "bo": 0.12,
    "bl": ([0.50, 1.05], [0.55, 0.0]),
    "cr": ([0.22, 0.45, 0.85, 1.45], [-0.26, -0.22, -0.08, 0.0]),
    "fa": ([-0.75, -0.28], [0.20, 1.0]), "hyd": None, "rate": "v11",
    "db": None, "jv": 0.65,
    "ju": ([0.05, 0.08, 0.14, 0.45, 0.65], [0.7, 0.9, 1.8, 1.8, 0.8]),
    "jl": None,
  },
}


def _cfg(version=None):
  ver = version or ACTIVE_VERSION
  if ver not in _CFGS:
    raise ValueError(f"Unsupported creep_fix version: {ver}")
  return _CFGS[ver]


def apply_accel(cc, CS, accel, stopping, actuators, version=None):
  """Apply low-speed creep/stop-feathering and decel ramp-in at 100 Hz."""
  if not cc.CP.openpilotLongitudinalControl or getattr(cc, "pedal_interceptor", None) is not None:
    return accel, stopping
  c = _cfg(version)
  vl = CS.cp.vl if CS.cp is not None else None
  lon_ac = float(vl["ESP12"]["LONG_ACCEL"]) if (vl is not None and "ESP12" in vl and "LONG_ACCEL" in vl["ESP12"]) else float(CS.out.aEgo)
  eff_ac = float(min(lon_ac, CS.out.aEgo + c["eff_off"]))

  dc_active = False
  if c["dc_ramp"]:
    dc_active = bool(vl is not None and "TCS13" in vl and vl["TCS13"]["DCEnable"] == 1)
    tqi_scc = float(vl["TCS13"]["TQI_SCC"]) if (vl is not None and "TCS13" in vl and "TQI_SCC" in vl["TCS13"]) else 0.0
    if dc_active:
      cc.dc_engage_frames = min(getattr(cc, "dc_engage_frames", 100) + 1, 100)
    else:
      cc.dc_engage_frames = 0 if (tqi_scc > 0.5 or CS.out.aEgo > -0.15 or lon_ac > -0.15) else 14
    cc.hyundai_jerk.dc_engage_frames = cc.dc_engage_frames

  whl_ss = False
  if c["whl"] == "can":
    w = vl["WHL_SPD11"] if (vl is not None and "WHL_SPD11" in vl) else None
    whl_ss = bool(w is not None and max(w["WHL_SPD_FL"], w["WHL_SPD_FR"], w["WHL_SPD_RL"], w["WHL_SPD_RR"]) < 0.1)
    cc.whl_standstill_count = getattr(cc, "whl_standstill_count", 0) + 1 if whl_ss else 0

  if stopping:
    esp_ss = bool(vl is not None and "TCS13" in vl and vl["TCS13"]["StandStill"] == 1)
    raw_ss = bool(esp_ss or CS.out.vEgoRaw < 0.05 or CS.out.vEgo < 0.05)
    cc.standstill_count = getattr(cc, "standstill_count", 0) + 1 if raw_ss else 0
    if c["whl"] == "ws":
      whl_ss = bool(max(CS.out.wheelSpeeds.fl, CS.out.wheelSpeeds.fr, CS.out.wheelSpeeds.rl, CS.out.wheelSpeeds.rr) < 0.03)
      cc.whl_standstill_count = getattr(cc, "whl_standstill_count", 0) + 1 if whl_ss else 0
      cc.low_v_crawl_count = getattr(cc, "low_v_crawl_count", 0) + 1 if (CS.out.vEgo < 0.28 and not raw_ss and not whl_ss) else 0
    real_ss = bool(cc.standstill_count >= 12 or (c["whl"] is not None and cc.whl_standstill_count >= 28))
    if real_ss or actuators.aTarget <= -1.0 or (CS.out.vEgo > 0.14 and eff_ac > 0.04) or CS.out.aEgo > 0.06:
      cc.stop_req_latched = True

    if not getattr(cc, "stop_req_latched", False):
      stopping = False
      if c["latch_var"]:
        setattr(cc, c["latch_var"], 0)
      if c["whl"] == "can":
        cc.low_v_crawl_count = getattr(cc, "low_v_crawl_count", 0) + 1 if (CS.out.vEgo < 0.28 and not raw_ss and not whl_ss) else 0
        crawl_guard = float(np.clip((cc.low_v_crawl_count - 120) * 0.0020, 0.0, 0.22))
        stop_feather = float(np.interp(CS.out.vEgo, *c["sf"]) - crawl_guard)
        min_decel = float(np.interp(CS.out.vEgo, *c["md"]))
        a_boost = float(np.interp(eff_ac - min_decel, *c["ab"]))
        target_accel = float(stop_feather + a_boost)
        prev_accel = float(getattr(cc, "accel_feather_last", accel))
        down_cond = (CS.out.vEgo > 0.14 and eff_ac > min_decel + 0.04) or prev_accel > -0.28 or crawl_guard > 0.0
      else:
        stop_feather = float(np.interp(CS.out.vEgo, *c["sf"]))
        min_decel = float(np.interp(CS.out.vEgo, *c["md"]))
        a_boost = float(np.interp(eff_ac - min_decel, *c["ab"]))
        if c["whl"] == "ws":
          crawl_guard = float(np.clip((cc.low_v_crawl_count - 120) * 0.0020, 0.0, 0.22))
          target_accel = float(stop_feather + a_boost - crawl_guard)
          prev_accel = float(getattr(cc, "accel_feather_last", accel))
          down_cond = (CS.out.vEgo > 0.14 and eff_ac > -0.02) or prev_accel > -0.28 or crawl_guard > 0.0
        else:
          target_accel = float(stop_feather + a_boost)
          prev_accel = float(getattr(cc, "accel_feather_last", accel))
          down_cond = (CS.out.vEgo > 0.14 and eff_ac > -0.02) or prev_accel > stop_feather + 0.02
      down_step = 0.005 if down_cond else 0.0
      up_step = float(np.interp(eff_ac - min_decel, *c["us"])) if CS.out.vEgo > c["us_v"] else c["us_def"]
      accel = float(np.clip(target_accel, prev_accel - down_step, prev_accel + up_step))
    else:
      prev_accel = float(getattr(cc, "accel_feather_last", accel))
      if c["latch_var"]:
        cnt = getattr(cc, c["latch_var"], 0) + 1
        setattr(cc, c["latch_var"], cnt)
        hold_step = 0.0 if cnt <= 25 else 0.0018
      else:
        hold_step = 0.0025
      accel = float(max(min(accel, -0.50), prev_accel - hold_step)) if actuators.aTarget > -1.0 else float(min(accel, -0.50))
    cc.accel_feather_last = float(accel)
    return accel, stopping

  cc.stop_req_latched = False
  cc.standstill_count = 0
  if c["whl"] is not None:
    cc.low_v_crawl_count = 0
    if c["whl"] == "ws":
      cc.whl_standstill_count = 0
    setattr(cc, c["latch_var"], 0)

  if c["dc_ramp"]:
    if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo > 1.15:
      prev_accel = float(getattr(cc, "accel_feather_last", accel))
      a_jerk = (actuators.aTarget - getattr(cc, "prev_a_target", actuators.aTarget)) * 100.0
      cc.prev_a_target = float(actuators.aTarget)
      if actuators.aTarget > -0.15 and a_jerk < -0.45 and accel > actuators.aTarget:
        trim = float(np.interp(a_jerk, [-1.50, -0.45], [0.85, 0.0]))
        accel = float(accel * (1.0 - trim) + actuators.aTarget * trim)
      if accel < -0.02 and cc.dc_engage_frames < 28:
        if not dc_active:
          down_rate = 0.020 if prev_accel > -0.44 else 0.0045
          stage_floor = float(max(actuators.aTarget, -0.58))
          accel = float(max(accel, prev_accel - down_rate, stage_floor))
        else:
          down_rate = float(np.interp(cc.dc_engage_frames, [1, 10, 24], [0.018, 0.032, 0.055]))
          accel = float(max(accel, prev_accel - down_rate))
    else:
      cc.prev_a_target = float(actuators.aTarget)

  if actuators.longControlState == LongCtrlState.pid and CS.out.vEgo < 1.5 and actuators.aTarget < -0.05:
    bv_ok = True if c["bv"] is None else (CS.out.vEgo < c["bv"])
    if bv_ok and actuators.aTarget > c["ba"] and accel < actuators.aTarget - c["bo"]:
      blend = float(np.interp(CS.out.vEgo, *c["bl"]))
      accel = float(accel * (1.0 - blend) + (actuators.aTarget - c["bo"]) * blend)
    creep_comp = float(np.interp(CS.out.vEgo, *c["cr"]))
    fade_by_target = float(np.interp(actuators.aTarget, [-0.20, -0.05], [1.0, 0.0]))
    fade_by_accel = float(np.interp(accel, *c["fa"]))
    accel = float(np.clip(accel + creep_comp * fade_by_target * fade_by_accel, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))

    if c["hyd"] == "v13" and CS.out.vEgo < 0.95 and actuators.aTarget > -0.75:
      hyd_env = float(np.interp(CS.out.vEgo, [0.14, 0.25, 0.42, 0.65, 0.92], [-0.29, -0.38, -0.44, -0.52, -0.64]))
      env_weight = float(np.interp(CS.out.aEgo, [-0.26, -0.12], [1.0, 0.0]) * np.interp(eff_ac, [-0.28, -0.15], [1.0, 0.0]))
      accel = float(accel * (1.0 - env_weight) + max(accel, hyd_env) * env_weight)

    prev_accel = float(getattr(cc, "accel_feather_last", accel))
    if c["rate"] == "v14":
      if actuators.aTarget > -1.05:
        hyd_env = float(np.interp(CS.out.vEgo, [0.14, 0.25, 0.42, 0.65, 0.92, 1.15, 1.45], [-0.29, -0.37, -0.43, -0.48, -0.53, -0.58, -0.72]))
        min_env_ac = -0.10 if CS.out.vEgo > 0.55 else -0.15
        env_weight = float(np.interp(CS.out.aEgo, [-0.24, -0.10], [1.0, 0.0]) * np.interp(eff_ac, [min_env_ac - 0.12, min_env_ac], [1.0, 0.0]))
        accel = float(accel * (1.0 - env_weight) + max(accel, hyd_env) * env_weight)
        in_handoff = bool(0.55 < CS.out.vEgo < 1.15 and CS.out.aEgo < -0.14 and prev_accel <= -0.44)
        down_lim = 0.0 if (in_handoff or eff_ac < min(actuators.aTarget - 0.04, -0.36)) else 0.004
        base_up_lim = float(np.interp(eff_ac - actuators.aTarget, [-0.05, 0.12], [0.0038, 0.0022])) if CS.out.vEgo > 0.52 else 0.0038
        up_lim = max(base_up_lim, 0.0110) if (env_weight > 0.5 and prev_accel < hyd_env - 0.01) else base_up_lim
        accel = float(np.clip(accel, prev_accel - down_lim, prev_accel + up_lim))
    elif c["rate"] == "v11":
      if CS.out.vEgo < 0.95 and actuators.aTarget > -0.80 and eff_ac < -0.18:
        accel = float(max(accel, prev_accel))
    else:
      if CS.out.vEgo < 1.00 and actuators.aTarget > -0.80:
        down_lim = 0.0 if eff_ac < min(actuators.aTarget - 0.04, -0.42) else 0.004
        up_lim = float(np.interp(eff_ac - actuators.aTarget, *c["up"])) if CS.out.vEgo > 0.52 else c["up_def"]
        accel = float(np.clip(accel, prev_accel - down_lim, prev_accel + up_lim))

  cc.accel_feather_last = float(accel)
  return accel, stopping


def apply_jerk(hj, CP, CS, accel, actuators, jerk_max_l, version=None):
  """Apply legacy CAN jerk shaping and zero-out comfort band at 50 Hz."""
  c = _cfg(version)
  if c["db"] == "smooth":
    decel_boost = float(np.interp(-accel, [0.25, 0.80, 1.80, 2.80], [0.0, 0.6, 2.0, 4.0]) * np.interp(CS.out.vEgo, [1.10, 1.45], [0.0, 1.0]))
  elif c["db"] == "step":
    decel_boost = float(np.interp(-accel, [0.25, 0.80, 1.80, 2.80], [0.0, 0.6, 2.0, 4.0])) if CS.out.vEgo > 1.15 else 0.0
  else:
    decel_boost = 0.0

  hj.jerk_l = min(max(1.0, -hj.jerk * 4.0) + decel_boost, jerk_max_l) if c["db"] else min(max(1.0, -hj.jerk * 4.0), jerk_max_l)
  vl = CS.cp.vl if CS.cp is not None else None
  dc_active = bool(vl is not None and "TCS13" in vl and vl["TCS13"]["DCEnable"] == 1)
  if c["dc_ramp"]:
    dc_frames = getattr(hj, "dc_engage_frames", 100)
    if CS.out.vEgo > 1.15 and accel < -0.05 and dc_frames < 28:
      dc_jerk_cap = 1.5 if not dc_active else float(np.interp(dc_frames, [1, 8, 18, 26], [1.8, 2.4, 3.6, 5.0]))
      hj.jerk_l = min(hj.jerk_l, dc_jerk_cap)

  if CS.out.vEgo < c["jv"]:
    hj.jerk_u = max(hj.jerk_u, float(np.interp(CS.out.vEgo, *c["ju"])))
    if c["hyd"] == "v14" and dc_active and 0.50 < CS.out.vEgo < 1.10 and actuators.aTarget > -0.95 and CS.out.aEgo < -0.10:
      hj.jerk_l = float(np.interp(CS.out.vEgo, [0.50, 0.65, 0.95, 1.10], [1.0, 0.7, 0.7, 1.0]))
    elif c["jl"] is not None:
      hj.jerk_l = max(hj.jerk_l, float(np.interp(CS.out.vEgo, *c["jl"])))

  hj.cb_upper = 0.0
  hj.cb_lower = 0.0
