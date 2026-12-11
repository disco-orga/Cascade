from cluster import Cluster
from services.mosquitto import Mosquitto
from services.mqtt_bridge import Ros2ToMqtt, MqttToRos2
from backends.expeca import ExpecaBackend, ExpecaNode
from backends.docker_backend import DockerBackend


# EXPECA deployment
remote = Cluster(
    backend=ExpecaBackend(),
    max_concurrency=1,
)

remote.reserve_node(
    ExpecaNode("worker-10", days=0, hours=8)
)

remote.add(Mosquitto(
    public=True,
    redeploy=True,
))

sender = Ros2ToMqtt(
    broker_host="mosquitto",
    topics={"/test/input": "/robot/test"},
)

sender.depends_on("mosquitto")
remote.add(sender)

remote.run()


# Retrieve the public IP
broker_ip = remote.resolve_public_ip("mosquitto")

if broker_ip is None:
    raise RuntimeError("Mosquitto has no public IP")

print(f"Remote MQTT broker: {broker_ip}:1883")

# Laptop deployment
local = Cluster(
    backend=DockerBackend(host_network=True),
    max_concurrency=1,
)

local.reserve_node("node")

local.add(MqttToRos2(
    broker_host=broker_ip,
    topics={"/robot/test": "/test/output"},
))

local.run()
