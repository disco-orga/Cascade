import os
import sys
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Cascade", "src"))

from cluster import Cluster
from component import Component

from backends.expeca import ExpecaBackend, ExpecaNode
from backends.docker_backend import DockerBackend

from services.zenoh import Zenoh
from services.mosquitto import Mosquitto
from services.beacon import Beacon
from services.vider import Vider
from services.mqtt_bridge import Ros2ToMqtt, MqttToRos2


# ---------------------------------------------------------
# Settings
# ---------------------------------------------------------

parser = argparse.ArgumentParser()
parser.add_argument("--move", action="store_true")
args = parser.parse_args()

ROBOT_IP = "192.168.1.194"
ARM_MOTION = args.move

TEXT = "TECOSA"
TABLE_Z = -0.01
TEXT_Y = -0.05
PEN_GRIP = 0.075
PEN_BELOW = 0.07
WRITE_SPEED = 0.04

WORKER = "worker-10"
ROBOT_NODE = "robot-pc"

EDGE_DOMAIN = 2
ROBOT_DOMAIN = 1

EDGE_IMAGE = "arm-ik-demo"
ROBOT_IMAGE = "arm-ik-demo-real"

# Replace with the actual topic mappings.
topics_expeca = {
    "/test/input": "/robot/test",
}

topics_local = {
    "/robot/test": "/test/output",
}

# ---------------------------------------------------------
# Shared environment
# ---------------------------------------------------------

env = {
    "BROKER": "mosquitto",
    "BROKER_PORT": "1883",
    "VIDER_HOST": "vider",
    "VIDER_PORT": "1666",
    "ROBOT": "lite6",
    "WRITE_ON": "table",
    "TABLE_Z": str(TABLE_Z),
    "PEN_GRIP": str(PEN_GRIP),
    "PEN_BELOW": str(PEN_BELOW),
    "GRIPPER": "true",
    "MAX_JOINT_JUMP": "0.6",
    "REQUIRE_ENABLE": "true",
}


# ---------------------------------------------------------
# EXPECA cluster
# ---------------------------------------------------------

remote = Cluster(
    backend=ExpecaBackend(),
    max_concurrency=1,
)

worker = ExpecaNode(WORKER, days=0, hours=8)
remote.reserve_node(worker)


# ---------------------------------------------------------
# DISCO infrastructure
# ---------------------------------------------------------

remote.add(Mosquitto(
    public=True,
    redeploy=True,
    config_path=os.path.join(HERE, "mosquitto.conf"),
))

vider = Vider(
    public=True,
    tcp_port=1666,
)

vider.expose_port(1666, 1666)

remote.add_streaming(
    beacon=Beacon(),
    vider=vider,
)


# ---------------------------------------------------------
# Remote Zenoh router
# ---------------------------------------------------------

router = Zenoh(redeploy=True)
remote.add(router)

edge_ros_env = router.ros_env(
    domain_id=EDGE_DOMAIN,
)


# ---------------------------------------------------------
# ROS2 -> MQTT bridge
# ---------------------------------------------------------

sender = Ros2ToMqtt(
    broker_host="mosquitto",
    topics=topics_expeca,
    env=edge_ros_env,
    redeploy=True,
)

sender.depends_on("mosquitto")
sender.depends_on(router.name)
remote.add(sender)


# ---------------------------------------------------------
# IK planner
# ---------------------------------------------------------

planner = Component(
    EDGE_IMAGE,
    name="planner",
    command=[
        "ros2", "launch",
        "arm_ik_demo", "edge.launch.py",
    ],
    env={**env, **edge_ros_env},
    stdout=True,
    redeploy=True,
)

planner.depends_on("mosquitto")
planner.depends_on(sender.name)
remote.add(planner)


# ---------------------------------------------------------
# Camera overlay
# ---------------------------------------------------------

overlay = Component(
    EDGE_IMAGE,
    name="overlay",
    command=[
        "ros2", "run",
        "arm_ik_demo", "overlay",
    ],
    env={**env, **edge_ros_env},
    stdout=True,
    redeploy=True,
)

overlay.depends_on("mosquitto")
overlay.depends_on("vider")
overlay.depends_on(router.name)
remote.add(overlay)


# ---------------------------------------------------------
# Video viewer
# ---------------------------------------------------------

viewer = Component(
    EDGE_IMAGE,
    name="viewer",
    command=[
        "ros2", "run",
        "arm_ik_demo", "video_viewer",
    ],
    env={**env, **edge_ros_env},
    redeploy=True,
)

viewer.expose_port(8080, 8080)
viewer.depends_on("vider")
viewer.depends_on(router.name)
remote.add(viewer)


# ---------------------------------------------------------
# Deploy EXPECA
# ---------------------------------------------------------

remote.run()

broker_ip = remote.resolve_public_ip("mosquitto")
vider_ip = remote.resolve_public_ip("vider")

if broker_ip is None:
    raise RuntimeError("Mosquitto has no public IP")

if vider_ip is None:
    raise RuntimeError("Vider has no public IP")

print(f"Remote MQTT broker: {broker_ip}:1883")
print(f"Remote Vider: {vider_ip}:1666")


# ---------------------------------------------------------
# Laptop cluster
# ---------------------------------------------------------

local = Cluster(
    backend=DockerBackend(host_network=True),
    max_concurrency=1,
)

local.reserve_node(ROBOT_NODE)


# ---------------------------------------------------------
# Local Zenoh router
# ---------------------------------------------------------

local_router = Zenoh(redeploy=True)
local.add(local_router)

robot_ros_env = local_router.ros_env(
    domain_id=ROBOT_DOMAIN,
    host="127.0.0.1",
)


# ---------------------------------------------------------
# MQTT -> ROS2 bridge
# ---------------------------------------------------------

receiver = MqttToRos2(
    broker_host=broker_ip,
    topics=topics_local,
    env=robot_ros_env,
    redeploy=True,
)

receiver.depends_on(local_router.name)
local.add(receiver)


# ---------------------------------------------------------
# Robot driver + adapter + camera
# ---------------------------------------------------------

robot = Component(
    ROBOT_IMAGE,
    name="robot",
    command=[
        "ros2", "launch",
        "arm_ik_demo", "robot.launch.py",
    ],
    env={
        **env,
        **robot_ros_env,
        "BROKER": broker_ip,
        "VIDER_HOST": vider_ip,
        "DRIVER": "xarm",
        "ROBOT_IP": ROBOT_IP,
        "ARM_MOTION": "true" if ARM_MOTION else "false",
        "MAX_JOINT_VELOCITY": "0.5",
        "MAX_JOINT_ACCELERATION": "1.0",
    },
    node=ROBOT_NODE,
    stdout=True,
    redeploy=True,
    fetch_image=False,
)

robot.depends_on(receiver.name)
local.add(robot)

local.run()

# ---------------------------------------------------------
# Writer
# ---------------------------------------------------------

input("Press Enter when the planner and robot are ready...")

writer = Component(
    EDGE_IMAGE,
    name="writer",
    command=[
        "ros2", "run",
        "arm_ik_demo", "mqtt_writer",
    ],
    env={
        **env,
        **edge_ros_env,
        "TEXT": TEXT,
        "TEXT_Y": str(TEXT_Y),
        "WRITE_SPEED": str(WRITE_SPEED),
        "REPEAT_EVERY": "0",
    },
    stdout=True,
    redeploy=True,
)

writer.depends_on("planner")

# Deploy only the writer using the existing backend.
# All its dependencies have already been deployed.

remote.add(writer)
writer.deployment_workflow(worker).process(remote.backend)

print("Writer deployed.")
