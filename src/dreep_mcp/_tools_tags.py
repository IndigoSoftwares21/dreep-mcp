"""Tagging and image-search tools.

Tagging labels an image with what is in it; search finds stored images by one
of those labels, or by a plain-language description, once they are indexed.
"""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Annotated, Any

from pydantic import Field

from dreep_mcp import _annotations as hints
from dreep_mcp import _constants as c
from dreep_mcp import _params as p
from dreep_mcp._file_input import resolve_file
from dreep_mcp._tool_call import run
from dreep_mcp._tool_host import ToolHost

Limit = Annotated[int | None, Field(ge=1, description="Most results to return.")]
TagLimit = Annotated[int | None, Field(ge=1, le=200, description="Most tags to return.")]
Score = Annotated[
    float | None, Field(ge=0, le=1, description="Leave out matches scoring below this, 0 to 1.")
]


async def _listed(key: str, call: Awaitable[list[Any]]) -> dict[str, Any]:
    """Wraps a list result, because a tool result must be an object."""
    return {key: await call}


def register_tag_tools(host: ToolHost) -> None:
    server, client, settings = host.server, host.client, host.settings

    @server.tool(annotations=hints.CREATE)
    async def tag_image(
        *,
        path: p.FilePath = None,
        content_base64: p.ContentBase64 = None,
        filename: p.Filename = None,
        min_confidence: Annotated[
            float | None,
            Field(ge=0, le=100, description="Leave out tags Dreep is less sure of than this."),
        ] = None,
    ) -> dict[str, Any]:
        """Tags an image without storing it, and returns `tags` and whether it was `cached`.

        Each tag has `name` and `confidence`. Charged per image unless cached. To keep
        tags on an image already in Dreep, use tag_media instead.
        """
        file = resolve_file(settings, path, content_base64, filename)
        return await run(
            client.tag_image(file.source, filename=file.filename, min_confidence=min_confidence)
        )

    @server.tool(annotations=hints.CREATE)
    async def tag_media(*, media_id: p.MediaId) -> dict[str, Any]:
        """Tags a stored image now and saves the tags on it.

        Returns `tag_status`, the saved `tags`, and whether it was `cached`. Charged
        per image unless already tagged; tags you set yourself are kept.
        """
        return await run(client.tag_media(media_id))

    @server.tool(annotations=hints.READ)
    async def get_media_tags(*, media_id: p.MediaId) -> dict[str, Any]:
        """A stored image's saved tags and whether background tagging has finished. Free."""
        return await run(client.get_media_tags(media_id))

    @server.tool(annotations=hints.CREATE)
    async def set_media_tags(
        *,
        media_id: p.MediaId,
        tags: Annotated[
            list[str],
            Field(
                max_length=50,
                description=(
                    "The complete tag list; anything else is removed. Up to 50 tags of "
                    "letters, numbers, spaces and hyphens. An empty list removes every tag."
                ),
            ),
        ],
    ) -> dict[str, Any]:
        """Replaces an image's tags with your list, and returns the saved `tags`. Free."""
        return await run(_listed(c.KEY_TAGS, client.set_media_tags(media_id, tags=tags)))

    @server.tool(annotations=hints.READ)
    async def list_tags(
        *,
        query: Annotated[
            str | None, Field(description="Only tags starting with this text, for autocomplete.")
        ] = None,
        limit: TagLimit = None,
    ) -> dict[str, Any]:
        """The project's tags with image counts, most used first. Free."""
        return await run(_listed(c.KEY_TAGS, client.list_tags(query=query, limit=limit)))

    @server.tool(annotations=hints.CREATE)
    async def index_media(*, media_id: p.MediaId) -> dict[str, Any]:
        """Indexes a stored image for find_similar_media and search_media.

        Charged per image unless already indexed. Uploads can pass auto_index instead.
        """
        return await run(client.index_media(media_id))

    @server.tool(annotations=hints.READ)
    async def find_similar_media(
        *,
        media_id: Annotated[str, Field(description="An indexed image's `id`.")],
        limit: Limit = None,
        min_score: Score = None,
    ) -> dict[str, Any]:
        """The indexed images that look most like this one, best first, as `assets`. Free.

        The image itself isn't returned. It must be indexed first; similar images
        usually score 0.8 and up.
        """
        call = client.find_similar_media(media_id, limit=limit, min_score=min_score)
        return await run(_listed(c.KEY_ASSETS, call))

    @server.tool(annotations=hints.READ)
    async def search_media(
        *,
        query: Annotated[
            str,
            Field(
                min_length=1,
                max_length=300,
                description="What to find, e.g. 'red sneakers on a white background'.",
            ),
        ],
        limit: Limit = None,
        min_score: Score = None,
    ) -> dict[str, Any]:
        """Finds indexed images by a plain-language description, best first, as `assets`. Free.

        Works without tags; only images indexed with index_media (or auto_index) can
        match. Text matches usually score 0.2 to 0.35.
        """
        call = client.search_media(query, limit=limit, min_score=min_score)
        return await run(_listed(c.KEY_ASSETS, call))
