"""Where parts can run. `host:` in deploy/environments.yaml picks one of these.

To add a host, write a module with a Host in it and list it here.
"""

from gb_admin.hosts import docker, pipecat_cloud, vercel
from gb_admin.hosts.base import Host

HOSTS: dict[str, Host] = {
    host.name: host for host in (docker.LOCAL, docker.SSH, pipecat_cloud.HOST, vercel.HOST)
}
