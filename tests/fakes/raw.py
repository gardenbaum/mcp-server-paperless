"""The raw part of FakePaperless: a few real endpoints answered like Paperless 3.6.1 does.

The fake serves only what the contract tests and the tool tests ask for: the tag list (JSON,
paged by ``page_size``, only the tags the user may see), a queued PDF operation by its task id, a
document's file (``application/pdf``
or the document's own type) and nothing else; any other path is a 404 as for an unknown
endpoint. 3.6.1 answers a path without its trailing slash with a JSON 404 as well, which the
adapter reports with a hint on the slash (decision-116).
"""

import json
import re
from typing import TYPE_CHECKING

from mcp_server_paperless.domain.errors import NotFound
from mcp_server_paperless.domain.raw import RawReply

if TYPE_CHECKING:
    from collections.abc import Mapping


def unknown() -> NotFound:
    """The error for a path that is no endpoint: 3.6.1 answers a JSON 404."""
    return NotFound("The Paperless object does not exist or is not visible to this user.")


def slashless(path: str) -> NotFound:
    """The error for a path without its trailing slash: a 404 on 3.6.1, as the adapter words it."""
    return NotFound(
        f"Paperless has no endpoint or object at {path}.",
        hint="API paths end with a trailing slash; ask for an exact path such as /api/tags/.",
    )


def answer(  # noqa: PLR0913 -- one argument per thing it serves
    path: str,
    params: Mapping[str, str],
    tags: list[tuple[int, str]],
    file: tuple[bytes, str] | None,
    rows: list[dict[str, object]],
    *,
    max_bytes: int,
) -> RawReply:
    """The reply for ``path``.

    ``tags`` are (id, name) the user sees, ``file`` is (bytes, type), ``rows`` are tasks.
    """
    if not path.endswith("/"):
        raise slashless(path)
    if path == "/api/tags/":
        size = int(params.get("page_size", "25"))
        page = [{"id": number, "name": name} for number, name in tags][:size]
        body = json.dumps(
            {"count": len(tags), "next": None, "previous": None, "results": page}
        ).encode()
        content_type = "application/json"
    elif path == "/api/tasks/":
        found = [row for row in rows if row["task_id"] == params.get("task_id")]
        body = json.dumps(
            {"count": len(found), "next": None, "previous": None, "results": found}
        ).encode()
        content_type = "application/json"
    elif file is not None and re.fullmatch(r"/api/documents/\d+/download/", path):
        body, content_type = file
    else:
        raise unknown()
    if len(body) > max_bytes:
        return RawReply(status=200, content_type=content_type, body=b"", truncated=True)
    return RawReply(status=200, content_type=content_type, body=body, truncated=False)
