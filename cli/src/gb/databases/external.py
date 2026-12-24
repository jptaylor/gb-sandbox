"""Any Postgres that `gb` doesn't run. All it needs is the owner's address, so it never knows whose
it is. deploy/vendor has a guide for setting one up."""

from collections.abc import Mapping
from urllib.parse import quote, urlsplit

from gb.databases.base import Database

OWNER = "GB_DB_OWNER_URL"


def address(database: str, login: str, password: str, own: Mapping[str, str], inside: bool) -> str:
    """The owner's address, with another login and database."""
    owner = urlsplit(own[OWNER])
    if owner.scheme not in ("postgres", "postgresql") or not owner.hostname:
        raise ValueError
    place = f"{owner.hostname}:{owner.port or 5432}"
    netloc = f"{login}:{quote(password, safe='')}@{place}"
    return owner._replace(netloc=netloc, path=f"/{database}").geturl()


SPEC = Database(
    name="external",
    address=address,
    check=["connect to the database server as the owner"],
    create=[
        "create any missing databases and logins, as the owner",
        "let each login connect only to its own database",
    ],
    backup=["save both databases to a file with pg_dump, as the owner"],
    restore=["as the owner, load both databases with pg_restore from"],
    needs=(OWNER,),
)
