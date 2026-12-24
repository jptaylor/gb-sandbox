"""Any Postgres that `gb` doesn't run. All it needs is the owner's address, so it never knows whose
it is. deploy/vendor has a guide for setting one up."""

from collections.abc import Mapping
from urllib.parse import SplitResult, parse_qs, quote, unquote, urlsplit

from gb.databases.base import Database

OWNER = "GB_DB_OWNER_URL"


def address(database: str, login: str, password: str, own: Mapping[str, str], inside: bool) -> str:
    """The owner's address, with another login and database."""
    owner = _parse(own)
    host = f"[{owner.hostname}]" if ":" in (owner.hostname or "") else owner.hostname
    place = f"{host}:{owner.port or 5432}"
    netloc = f"{login}:{quote(password, safe='')}@{place}"
    query = f"sslmode={_sslmode(owner)}"
    return owner._replace(netloc=netloc, path=f"/{database}", query=query).geturl()


def owner(own: Mapping[str, str]) -> dict[str, str]:
    """What psql reads from its environment. An argument could be seen by other programs."""
    owner = _parse(own)
    sslmode = _sslmode(owner)
    return {
        "PGHOST": owner.hostname or "",
        "PGPORT": str(owner.port or 5432),
        "PGUSER": unquote(owner.username or ""),
        "PGPASSWORD": unquote(owner.password or ""),
        "PGDATABASE": unquote(owner.path[1:]) or "postgres",
        "PGSSLMODE": sslmode,
        "PGSSLROOTCERT": "" if sslmode == "disable" else "system",
    }


def _parse(own: Mapping[str, str]) -> SplitResult:
    owner = urlsplit(own[OWNER])
    if owner.scheme not in ("postgres", "postgresql") or not owner.hostname or not owner.username:
        raise ValueError
    return owner


def _sslmode(owner: SplitResult) -> str:
    """Always check who we're talking to, unless the address turns encryption off. Providers often
    write `require`, which encrypts but trusts anyone."""
    off = parse_qs(owner.query).get("sslmode") == ["disable"]
    return "disable" if off else "verify-full"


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
    owner=owner,
    needs=(OWNER,),
)
