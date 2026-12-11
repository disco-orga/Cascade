import docker
from backends.backend import Backend
from docker.errors import NotFound, ImageNotFound, APIError

class DockerBackend(Backend):

    def __init__(self, network_name = "docker_testbed", clean_before = False, host_network=False):
        self.network_name = network_name
        self.client = docker.from_env()
        self.image_count = {}
        self.containers = []
        self.clean_before = clean_before
        self.host_network = host_network

    def setup(self):
        if self.host_network:
            return

        try:
            return self.client.networks.get(self.network_name)
        except NotFound:
            return self.client.networks.create(
                self.network_name,
                check_duplicate=True,
            )        

    def reserve_node(self, node):
        pass

    def _remove_one_container(self, container_id):
        container = self.client.containers.get(container_id)
        print(f"Removing container {container.name}")
        container.remove(force=True)

    def resolve_name(self, name):
        return name

    def wait_for(self, host, port, timeout):
        import time

        deadline = time.time() + timeout

        while time.time() < deadline:
            try:
                container = self.client.containers.get(host)
                exit_code, _ = container.exec_run(f"nc -z localhost {port}")
                if exit_code == 0:
                    return
            except NotFound:
                pass
            time.sleep(0.2)
        raise RuntimeError(f"Timeout waiting for {host}:{port}")

    def log_container_runtime(self, container, name, component):
        import threading
        import logging

        def stream_logs(container, name, component):
            logger = logging.getLogger(name)
            try:
                for line in container.logs(
                    stream=True,
                    stderr=component.stderr,
                    stdout=component.stdout
                ):
                    logger.info(line.decode().strip())
            except Exception as e:
                logger.error(f"log stream crashed: {e}")

        threading.Thread(
            target=stream_logs,
            args=(container, name, component),
            daemon=True
        ).start()

            
    def deploy(self, component, node):

        """Deploy an image to a given node."""
        name = component.name
        image = component.get_image()
        entrypoint = component.entrypoint
        
        command = None
        if component.command is not None:
            command = " ".join(component.command)

        ports = component.ports

        if name is None:
            base_name = f"{image}-{node}"
            count = self.image_count.get(base_name, 0)
            name = base_name if count == 0 else f"{base_name}_{count}"
            self.image_count[base_name] = count + 1

        if component.redeploy:
            try:
                self._remove_one_container(name)
            except NotFound:
                pass

        try:
            volumes = {
                k: { "bind": v, "mode": "ro" }
                for k, v in component.mounting.items()
            }
            
            network_args = (
                {"network_mode": "host"}
                if self.host_network
                else {"network": self.network_name}
            )

            print(f"Deploying {name} with image {image}")

            container = self.client.containers.run(
                image,
                detach=True,
                entrypoint=entrypoint,
                labels={"node": node},
                name=name,
                command=command,
                ports=None if self.host_network else ports,
                volumes=volumes,
                environment=component.env,
                **network_args,
            )

            self.containers.append(name)

            if component.stderr or component.stdout:
                self.log_container_runtime(container, name, component)

        except ImageNotFound as e:
            raise RuntimeError(f"Image '{image}' not found for component '{name}'") from e

        except APIError as e:
            raise RuntimeError(
                f"Docker API error while deploying '{name}': {e.explanation}"
            ) from e

    def resolve_public_ip(self, name):
        return None
