from abc import ABC, abstractmethod

class Backend(ABC):

    @abstractmethod
    def reserve_node(self, node):
        """Remembers to reserve a specific node"""
        pass

    @abstractmethod
    def setup(self):
        """Called before the deployment to allocate nodes and manage network"""
        pass

    @abstractmethod
    def resolve_public_ip(self, name):
        """Return the public IP associated with a component, or None."""
        pass

    @abstractmethod
    def resolve_name(self, name):
        """Return the ip address associated to name, None otherwise"""

    @abstractmethod
    def deploy(self, node, component):
        """Deploy an image to a given node."""
        pass
