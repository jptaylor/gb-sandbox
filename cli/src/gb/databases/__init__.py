"""Where databases run. `database:` in deploy/environments.yaml picks one of these.

To add one, write a module with a Database in it and list it here. Parts only see a Postgres
address.
"""

from gb.databases import docker, external
from gb.databases.base import Database

DATABASES: dict[str, Database] = {spec.name: spec for spec in (docker.SPEC, external.SPEC)}

# The parts with a database, and the name each one reads its address from.
SETTINGS = {"world": "GB_DATABASE_URL", "api": "API_DATABASE_URL"}


def password(part: str) -> str:
    """The secret for the login a running part uses. It can't change the database's structure, and
    the part never sees the other one."""
    return f"GB_DB_{part.upper()}_PASSWORD"


def migrating(part: str) -> str:
    """The login that can change a database's structure."""
    return f"{part}_migrate"


def migrate_password(part: str) -> str:
    """The secret for that login."""
    return f"GB_DB_{part.upper()}_MIGRATE_PASSWORD"
