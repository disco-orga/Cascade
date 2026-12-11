import os
import yaml
import tempfile

from component import Component
from steps import Do, Deploy, Workflow


class MqttBridge(Component):

    def __init__(
        self,
        name,
        direction,
        topics,
        broker_host="mosquitto",
        broker_port=1883,
        domain_id=0,
        primitive=False,
        **kwargs,
    ):
        self.direction = direction
        self.topics = topics
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.primitive = primitive

        self.config_path = "/tmp/mqtt_bridge.yaml"

        args = {
            "name": name,
            "image": "ghcr.io/ika-rwth-aachen/mqtt_client:jazzy",
            "stdout": True,
            "stderr": True,
            "env": {
                "ROS_DOMAIN_ID": str(domain_id),
            },
            "command": [
                "ros2", "launch",
                "mqtt_client", "standalone.launch.xml",
                f"params_file:={self.config_path}",
            ],
        }

        args.update(kwargs)

        super().__init__(**args)

    def config(self, backend):

        host = self.broker_host

        try:
            host = backend.resolve_name(host)
        except RuntimeError:
            pass

        if self.direction == "ros2mqtt":
            source = "ros_topics"
            target = "mqtt_topic"
        else:
            source = "mqtt_topics"
            target = "ros_topic"

        bridge = {
            source: list(self.topics.keys()),
        }

        for src, dst in self.topics.items():
            bridge[src] = {
                target: dst,
                "primitive": self.primitive,
            }

        return {
            "/**/*": {
                "ros__parameters": {
                    "broker": {
                        "host": host,
                        "port": self.broker_port,
                    },
                    "client": {
                        "id": self.name,
                        "clean_session": True,
                    },
                    "bridge": {
                        self.direction: bridge,
                    },
                },
            },
        }

    def generate_config(self, backend):

        with tempfile.NamedTemporaryFile(
            mode="w+",
            suffix=".yaml",
            delete=False,
        ) as f:
            yaml.safe_dump(
                self.config(backend),
                f,
                sort_keys=False,
            )
            f.flush()
            os.chmod(f.name, 0o644)

            self.mount(f.name, self.config_path)

    def deployment_workflow(self, node):
        return Workflow([
            Do(lambda backend: self.generate_config(backend)),
            Deploy(self, node),
        ])


class Ros2ToMqtt(MqttBridge):

    def __init__(
        self,
        topics,
        name="ros2-to-mqtt",
        **kwargs,
    ):
        super().__init__(
            name=name,
            direction="ros2mqtt",
            topics=topics,
            **kwargs,
        )


class MqttToRos2(MqttBridge):

    def __init__(
        self,
        topics,
        name="mqtt-to-ros2",
        **kwargs,
    ):
        super().__init__(
            name=name,
            direction="mqtt2ros",
            topics=topics,
            **kwargs,
        )
