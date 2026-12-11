from component import Component


class Zenoh(Component):
    IMAGE = "ghcr.io/ika-rwth-aachen/mqtt_client:jazzy"

    def __init__(
        self,
        name="zenoh-router",
        port=7447,
        **kwargs,
    ):
        self.port = port

        args = {
            "name": name,
            "image": self.IMAGE,
            "entrypoint": ["bash", "-c"],
            "command": [
                "source /opt/ros/jazzy/setup.bash && "
                "unset ZENOH_CONFIG_OVERRIDE && "
                "exec ros2 run rmw_zenoh_cpp rmw_zenohd"
            ],
            "stdout": True,
            "stderr": True,
        }

        args.update(kwargs)
        super().__init__(**args)

        self.expose_port(port, 7447)

    def ros_env(self, domain_id=0, host=None):
        host = host if host is not None else self.name

        return {
            "ROS_DOMAIN_ID": str(domain_id),
            "RMW_IMPLEMENTATION": "rmw_zenoh_cpp",
            "ZENOH_ROUTER_CHECK_ATTEMPTS": "-1",
            "ZENOH_CONFIG_OVERRIDE": (
                'listen/endpoints=["tcp/0.0.0.0:0"];'
                f'connect/endpoints=["tcp/{host}:{self.port}"]'
            ),
        }
