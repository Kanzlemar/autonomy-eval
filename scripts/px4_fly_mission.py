"""Fly a copy of the 3-waypoint loop from public PX4 log 25adaca8 in PX4 SITL.

The waypoints and altitude are approximated from the log's position_setpoint_triplet (verified on the
log: the setpoints form a repeating loop of three points). The copy is a sim of the same mission shape,
not the same flight. The workflow (.github/workflows/px4-sim-pair.yml) collects the ULog afterwards.

Expects PX4 SITL to be listening on MAVSDK's default UDP port 14540.
"""
import asyncio

from mavsdk import System
from mavsdk.mission import MissionItem, MissionPlan
from mavsdk.param import ParamError

ALT_M = 25.0  # relative altitude; approximated from the real log's setpoints
SPEED_M_S = float("nan")  # unset, so the vehicle flies the legs at MPC_XY_CRUISE, as the real log's setpoints did (cruising_speed -1)
WAYPOINTS = [  # position_setpoint_triplet "current" points of 25adaca8, in order, one loop
    (37.134975, 126.723302),
    (37.133902, 126.721625),
    (37.134564, 126.721177),
]
TIMEOUT_S = 900
# Set before the mission. Values are the real vehicle's, read from log 25adaca8; the sim otherwise flies PX4
# defaults. Flight-control, speed, RTL and estimator settings only. The airframe (SYS_AUTOSTART, rotor geometry)
# and sensor calibration are left alone: the sim airframe differs and calibration is per device.
SIM_PARAMS = {
    # flight control
    "MC_ROLL_P": 5.0,
    "MC_PITCH_P": 4.8,
    "MC_ROLLRATE_P": 0.16,
    "MC_ROLLRATE_I": 0.16,
    "MC_ROLLRATE_D": 0.0005,
    "MC_PITCHRATE_D": 0.0005,
    "MC_YAWRATE_I": 0.06,
    "MC_YAWRATE_FF": 0.1,
    "MC_ROLLRATE_MAX": 140.0,
    "MC_PITCHRATE_MAX": 140.0,
    "MPC_TILTMAX_AIR": 25.0,
    "MPC_MAN_TILT_MAX": 30.0,
    "MPC_MAN_Y_MAX": 50.0,
    "MPC_JERK_MAX": 12.0,
    "MPC_ACC_HOR": 2.0,
    "MPC_ACC_HOR_MAX": 2.0,
    "MPC_ACC_DOWN_MAX": 2.0,
    "MPC_XY_VEL_P_ACC": 1.5,
    "MPC_XY_VEL_I_ACC": 0.2,
    "MPC_XY_VEL_D_ACC": 0.1,
    "MPC_YAWRAUTO_ACC": 45.0,
    # speed
    "MPC_XY_CRUISE": 8.0,
    "MPC_XY_VEL_MAX": 16.0,
    "MPC_VEL_MANUAL": 14.0,
    "MPC_Z_VEL_MAX_UP": 1.5,
    "MPC_Z_V_AUTO_UP": 1.5,
    # RTL
    "RTL_RETURN_ALT": 15.0,
    # estimator
    "EKF2_GPS_DELAY": 20.0,
    "EKF2_REQ_GPS_H": 10.0,
}


def item(lat: float, lon: float) -> MissionItem:
    return MissionItem(
        lat, lon, ALT_M, SPEED_M_S, True,
        float("nan"), float("nan"),
        MissionItem.CameraAction.NONE,
        float("nan"), float("nan"), float("nan"), float("nan"), float("nan"),
        MissionItem.VehicleAction.NONE,
    )


async def fly() -> None:
    drone = System()
    await drone.connect(system_address="udp://:14540")
    async for state in drone.core.connection_state():
        if state.is_connected:
            break
    # Set the parameters before the GPS health wait. Checked in the ULog of run 48005333846: the EKF2
    # GPS parameters still changed about 5 s after GPS fusion started (6.9 s in the old order), so this
    # order did not move the change earlier. Kept as harmless: the parameters are still set before arming.
    # Print the EKF2 GPS values as PX4 has them before this script sets anything. If the workflow's
    # PX4_PARAM_ environment variables applied at startup, the value shows here.
    for name in ("EKF2_GPS_DELAY", "EKF2_REQ_GPS_H"):
        try:
            print(f"startup {name} = {await drone.param.get_param_float(name)}", flush=True)
        except ParamError as e:
            print(f"startup {name} unreadable: {e}", flush=True)
    for name, value in SIM_PARAMS.items():
        try:
            await drone.param.set_param_float(name, value)
        except ParamError as e:
            raise SystemExit(f"could not set {name}: {e}")
    # Read every value back. A value PX4 did not keep stops the run, so a passing CI run means these were applied.
    bad = []
    for name, value in SIM_PARAMS.items():
        try:
            got = await drone.param.get_param_float(name)
        except ParamError as e:
            raise SystemExit(f"could not read {name}: {e}")
        ok = abs(got - value) <= 1e-3 * abs(value) + 1e-9
        print(f"{name} set {value} read {got}" + ("" if ok else "  <-- MISMATCH"), flush=True)
        if not ok:
            bad.append(name)
    if bad:
        raise SystemExit(f"parameters not applied: {bad}")
    async for health in drone.telemetry.health():
        if health.is_global_position_ok and health.is_home_position_ok:
            break
    await drone.mission.set_return_to_launch_after_mission(True)
    await drone.mission.upload_mission(MissionPlan([item(lat, lon) for lat, lon in WAYPOINTS]))
    await drone.action.arm()
    await drone.mission.start_mission()
    # is_mission_finished() instead of comparing progress.current with progress.total:
    # MAVSDK's index base for current is unverified; the official C++ example uses is_mission_finished().
    while not await drone.mission.is_mission_finished():
        await asyncio.sleep(1)
    print("mission finished, waiting for RTL disarm", flush=True)
    async for armed in drone.telemetry.armed():
        if not armed:
            break
    print("mission complete, vehicle disarmed", flush=True)


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(fly(), TIMEOUT_S))
