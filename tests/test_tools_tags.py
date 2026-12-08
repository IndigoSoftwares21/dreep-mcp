"""Tagging and image-search tools, through a real MCP client."""

from __future__ import annotations

import base64

import pytest

from tests.conftest import MakeServer
from tests.support import ASSET_ID, Recorder, body_json, call_error, call_ok, envelope, form_fields

pytestmark = pytest.mark.anyio

SEARCH_ITEM = {
    "id": ASSET_ID,
    "url": "https://cdn.example/a.webp",
    "filename": "a.webp",
    "type": "image/webp",
    "sizeBytes": "56696",
    "assetType": "image",
    "folder": "products",
    "tags": ["sneaker", "red"],
    "score": 0.31,
}


async def test_tag_image_from_inline_content(make_server: MakeServer) -> None:
    rec = Recorder(envelope({"tags": [{"name": "sneaker", "confidence": 98.2}], "cached": False}))
    content = base64.b64encode(b"image-bytes").decode()
    result = await call_ok(
        make_server(rec),
        "tag_image",
        {"content_base64": content, "filename": "shoe.jpg", "min_confidence": 80},
    )
    assert (rec.last.method, rec.last.url.path) == ("POST", "/api/v1/image-tagging")
    assert form_fields(rec.last) == {"minConfidence": "80"}
    assert result["tags"][0] == {"name": "sneaker", "confidence": 98.2}
    assert result["cached"] is False


async def test_tag_media_returns_status_and_tags(make_server: MakeServer) -> None:
    rec = Recorder(
        envelope(
            {
                "tagStatus": "done",
                "tags": [{"name": "red", "confidence": None, "source": "manual"}],
                "cached": True,
            }
        )
    )
    result = await call_ok(make_server(rec), "tag_media", {"media_id": ASSET_ID})
    assert (rec.last.method, rec.last.url.path) == ("POST", f"/api/v1/media/{ASSET_ID}/tags")
    assert (result["tag_status"], result["cached"]) == ("done", True)
    assert result["tags"][0]["source"] == "manual"


async def test_get_media_tags_is_read_only(make_server: MakeServer) -> None:
    rec = Recorder(
        envelope({"tagStatus": "pending", "tags": [{"name": "beach", "confidence": 91.0}]})
    )
    result = await call_ok(make_server(rec), "get_media_tags", {"media_id": ASSET_ID})
    assert (rec.last.method, rec.last.url.path) == ("GET", f"/api/v1/media/{ASSET_ID}/tags")
    assert result["tags"][0]["confidence"] == 91.0


async def test_set_media_tags_puts_the_complete_list(make_server: MakeServer) -> None:
    rec = Recorder(
        envelope({"tags": [{"name": "summer sale", "confidence": None, "source": "manual"}]})
    )
    result = await call_ok(
        make_server(rec),
        "set_media_tags",
        {"media_id": ASSET_ID, "tags": ["Summer Sale"]},
    )
    assert (rec.last.method, rec.last.url.path) == ("PUT", f"/api/v1/media/{ASSET_ID}/tags")
    assert body_json(rec.last) == {"tags": ["Summer Sale"]}
    assert result["tags"][0]["name"] == "summer sale"


async def test_list_tags_wraps_counts_and_maps_query(make_server: MakeServer) -> None:
    rec = Recorder(envelope({"tags": [{"name": "sneaker", "imageCount": 12}]}))
    result = await call_ok(make_server(rec), "list_tags", {"query": "sne", "limit": 10})
    assert (rec.last.method, rec.last.url.path) == ("GET", "/api/v1/tags")
    assert dict(rec.last.url.params) == {"limit": "10", "q": "sne"}
    assert result["tags"] == [{"name": "sneaker", "image_count": 12}]


async def test_index_media(make_server: MakeServer) -> None:
    rec = Recorder(envelope({"indexStatus": "pending", "cached": False}))
    result = await call_ok(make_server(rec), "index_media", {"media_id": ASSET_ID})
    assert (rec.last.method, rec.last.url.path) == (
        "POST",
        f"/api/v1/media/{ASSET_ID}/index",
    )
    assert result == {"index_status": "pending", "cached": False}


async def test_find_similar_media_wraps_assets(make_server: MakeServer) -> None:
    rec = Recorder(envelope({"assets": [SEARCH_ITEM]}))
    result = await call_ok(
        make_server(rec),
        "find_similar_media",
        {"media_id": ASSET_ID, "limit": 8, "min_score": 0.8},
    )
    assert (rec.last.method, rec.last.url.path) == (
        "GET",
        f"/api/v1/media/{ASSET_ID}/similar",
    )
    assert dict(rec.last.url.params) == {"limit": "8", "minScore": "0.8"}
    assert result["assets"][0]["tags"] == ["sneaker", "red"]
    assert result["assets"][0]["score"] == 0.31


async def test_search_media_wraps_assets(make_server: MakeServer) -> None:
    rec = Recorder(envelope({"assets": [SEARCH_ITEM]}))
    result = await call_ok(make_server(rec), "search_media", {"query": "red sneakers", "limit": 5})
    assert (rec.last.method, rec.last.url.path) == ("GET", "/api/v1/media/search")
    assert dict(rec.last.url.params) == {"limit": "5", "q": "red sneakers"}
    assert result["assets"][0]["filename"] == "a.webp"


async def test_bad_ids_are_rejected_before_sending(make_server: MakeServer) -> None:
    message = await call_error(make_server(Recorder()), "tag_media", {"media_id": "../usage"})
    assert "Invalid" in message


async def test_sdk_validation_reaches_the_agent(make_server: MakeServer) -> None:
    message = await call_error(
        make_server(Recorder()),
        "set_media_tags",
        {"media_id": ASSET_ID, "tags": ["bad_tag"]},
    )
    assert "Invalid tag" in message
