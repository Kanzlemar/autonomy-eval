"""Fly a copy of the 3-waypoint loop from public PX4 log 25adaca8 in PX4 SITL.

The waypoints and altitude are approximated from the log's position_setpoint_triplet (verified on the
log: the setpoints form a repeating loop of three points). The copy is a sim of the same mission shape,
not the same flight. The workflow (.github/workflows/px4-sim-pair.yml) collects the ULog afterwards.

Expects PX4 SITL to be listening on MAVSDK's default UDP port 14540.
"""
import asyncio

from mavsdk import System
from mavsdk.mission import MissionItem, MissionPlan

ALT_M = 25.0  # relative altitude; approximated from the real log's setpoints
SPEED_M_S = 5.0
WAYPOINTS = [  # position_setpoint_triplet "current" points of 25adaca8, in order, one loop
    (37.134975, 126.723302),
    (37.133902, 126.721625),
    (37.134564, 126.721177),
]
TIMEOUT_S = 900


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
