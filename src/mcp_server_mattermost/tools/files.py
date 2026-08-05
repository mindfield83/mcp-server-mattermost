"""File operations tools."""

import asyncio
import tempfile
from pathlib import Path
from typing import Annotated

from fastmcp.dependencies import Depends
from fastmcp.tools import tool
from pydantic import Field

from mcp_server_mattermost.client import MattermostClient
from mcp_server_mattermost.deps import get_client
from mcp_server_mattermost.enums import Capability, ToolTag
from mcp_server_mattermost.models import (
    ChannelId,
    FileDownloadResult,
    FileId,
    FileInfo,
    FileLink,
    FileUploadResponse,
    Post,
    PostId,
)


# Prefix length taken from the file ID to keep downloads of identically named
# attachments (screenshots are often all called "Unbenannt.JPG") apart.
_ID_PREFIX_LENGTH = 8


def _default_download_dir() -> Path:
    """Return the directory downloads land in when no target is given."""
    return Path(tempfile.gettempdir()) / "mattermost-downloads"


async def _download_to_disk(
    client: MattermostClient,
    file_id: str,
    save_dir: str | None,
) -> FileDownloadResult:
    """Fetch one file and write it below save_dir.

    The name comes from the server, so only its basename is used — a crafted
    name must not be able to escape the target directory.
    """
    info = await client.get_file_info(file_id=file_id)
    content = await client.download_file(file_id=file_id)

    target_dir = (
        Path(save_dir).expanduser()  # noqa: ASYNC240 — CPU-bound path handling, not blocking I/O
        if save_dir
        else _default_download_dir()
    )
    await asyncio.to_thread(target_dir.mkdir, parents=True, exist_ok=True)

    safe_name = Path(str(info.get("name") or file_id)).name or file_id
    target = target_dir / f"{file_id[:_ID_PREFIX_LENGTH]}-{safe_name}"
    await asyncio.to_thread(target.write_bytes, content)

    return FileDownloadResult(
        file_id=file_id,
        path=str(target.resolve()),
        name=safe_name,
        size=len(content),
        mime_type=str(info.get("mime_type") or ""),
    )


@tool(
    annotations={"destructiveHint": False},
    tags={ToolTag.MATTERMOST, ToolTag.FILE},
    meta={"capability": Capability.WRITE},
)
async def upload_file(
    channel_id: ChannelId,
    file_path: Annotated[str, Field(description="Local path to the file to upload")],
    filename: Annotated[str | None, Field(description="Override filename")] = None,
    client: MattermostClient = Depends(get_client),  # noqa: B008
) -> FileUploadResponse:
    """Upload a file to a channel.

    The file will be attached to messages in the specified channel.
    Returns file ID that can be used when posting messages with file_ids parameter.
    """
    data = await client.upload_file(
        channel_id=channel_id,
        file_path=file_path,
        filename=filename,
    )
    return FileUploadResponse(**data)


@tool(
    annotations={"readOnlyHint": True, "idempotentHint": True},
    tags={ToolTag.MATTERMOST, ToolTag.FILE},
    meta={"capability": Capability.READ},
)
async def get_file_info(
    file_id: FileId,
    client: MattermostClient = Depends(get_client),  # noqa: B008
) -> FileInfo:
    """Get metadata about an uploaded file.

    Returns file name, size, type, and upload information.
    Use to check file details before downloading or sharing.
    """
    data = await client.get_file_info(file_id=file_id)
    return FileInfo(**data)


@tool(
    annotations={"readOnlyHint": True, "idempotentHint": True},
    tags={ToolTag.MATTERMOST, ToolTag.FILE},
    meta={"capability": Capability.READ},
)
async def get_file_link(
    file_id: FileId,
    client: MattermostClient = Depends(get_client),  # noqa: B008
) -> FileLink:
    """Get a public link to download a file.

    Link can be shared with users who don't have Mattermost access.
    Link may expire based on server settings.
    """
    data = await client.get_file_link(file_id=file_id)
    return FileLink(**data)


@tool(
    annotations={"readOnlyHint": True, "idempotentHint": True},
    tags={ToolTag.MATTERMOST, ToolTag.FILE},
    meta={"capability": Capability.READ},
)
async def download_file(
    file_id: FileId,
    save_dir: Annotated[
        str | None,
        Field(description="Directory to save into (default: system temp/mattermost-downloads)"),
    ] = None,
    client: MattermostClient = Depends(get_client),  # noqa: B008
) -> FileDownloadResult:
    """Download a file attachment to the local filesystem.

    Returns the local path. Open that path with your own file tools to see the
    content — images and PDFs can be viewed directly, spreadsheets and archives
    with the matching tool.
    Use download_post_files to grab every attachment of a message at once.
    """
    return await _download_to_disk(client, file_id, save_dir)


@tool(
    annotations={"readOnlyHint": True, "idempotentHint": True},
    tags={ToolTag.MATTERMOST, ToolTag.FILE, ToolTag.POST},
    meta={"capability": Capability.READ},
)
async def download_post_files(
    post_id: PostId,
    save_dir: Annotated[
        str | None,
        Field(description="Directory to save into (default: system temp/mattermost-downloads)"),
    ] = None,
    client: MattermostClient = Depends(get_client),  # noqa: B008
) -> list[FileDownloadResult]:
    """Download every file attached to a message.

    Use this when someone sends a screenshot, a PDF or a spreadsheet and you
    need to look at it. Returns one local path per attachment; an empty list
    means the message has no attachments.
    """
    post = await client.get_post(post_id=post_id)
    file_ids = post.get("file_ids") or []

    return [await _download_to_disk(client, file_id, save_dir) for file_id in file_ids]


@tool(
    annotations={"destructiveHint": False},
    tags={ToolTag.MATTERMOST, ToolTag.FILE, ToolTag.POST},
    meta={"capability": Capability.WRITE},
)
async def post_files(
    channel_id: ChannelId,
    file_paths: Annotated[list[str], Field(description="Local paths of the files to send", min_length=1)],
    message: Annotated[str, Field(description="Message text (supports Markdown)", max_length=16383)] = "",
    root_id: Annotated[PostId | None, Field(description="Root post ID for threading")] = None,
    client: MattermostClient = Depends(get_client),  # noqa: B008
) -> Post:
    """Upload local files and post them in one step.

    Images appear inline in the channel, other types as attachments. Saves
    doing upload_file and post_message separately.
    """
    file_ids: list[str] = []
    for file_path in file_paths:
        upload = await client.upload_file(channel_id=channel_id, file_path=file_path)
        file_ids.extend(info["id"] for info in upload.get("file_infos", []))

    data = await client.create_post(
        channel_id=channel_id,
        message=message,
        root_id=root_id,
        file_ids=file_ids,
    )
    return Post(**data)
