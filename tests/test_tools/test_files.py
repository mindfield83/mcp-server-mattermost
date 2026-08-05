"""Tests for file tools."""

from pathlib import Path
from unittest.mock import AsyncMock

from mcp_server_mattermost.models import FileInfo, FileLink, FileUploadResponse, Post
from mcp_server_mattermost.tools import files

from .conftest import make_post_data


def make_file_info_data(
    file_id: str = "fl1234567890123456789012",
    name: str = "test.txt",
    **overrides,
) -> dict:
    """Create full file info mock data.

    Most fields required per Go source. Optional fields have omitempty in Go.
    """
    return {
        "id": file_id,
        "user_id": "us1234567890123456789012",
        "channel_id": "ch1234567890123456789012",
        "create_at": 1706400000000,
        "update_at": 1706400000000,
        "delete_at": 0,
        "name": name,
        "extension": "txt",
        "size": 1234,
        "mime_type": "text/plain",
        "post_id": "",
        "width": 0,
        "height": 0,
        "has_preview_image": False,
        **overrides,
    }


class TestUploadFile:
    """Tests for upload_file tool."""

    async def test_upload_file(self, mock_client: AsyncMock) -> None:
        """Test uploading a file returns FileUploadResponse model."""
        mock_client.upload_file.return_value = {"file_infos": [make_file_info_data()], "client_ids": []}

        result = await files.upload_file(
            channel_id="ch1234567890123456789012",
            file_path="/path/to/test.txt",
            client=mock_client,
        )

        assert isinstance(result, FileUploadResponse)
        assert len(result.file_infos) == 1
        assert isinstance(result.file_infos[0], FileInfo)

    async def test_upload_file_with_custom_name(self, mock_client: AsyncMock) -> None:
        """Test uploading a file with custom filename."""
        mock_client.upload_file.return_value = {
            "file_infos": [make_file_info_data(name="custom.txt")],
            "client_ids": [],
        }

        await files.upload_file(
            channel_id="ch1234567890123456789012",
            file_path="/path/to/test.txt",
            filename="custom.txt",
            client=mock_client,
        )

        mock_client.upload_file.assert_called_once_with(
            channel_id="ch1234567890123456789012",
            file_path="/path/to/test.txt",
            filename="custom.txt",
        )


class TestGetFileInfo:
    """Tests for get_file_info tool."""

    async def test_get_file_info(self, mock_client: AsyncMock) -> None:
        """Test getting file info returns FileInfo model."""
        mock_client.get_file_info.return_value = make_file_info_data(size=1234)

        result = await files.get_file_info(
            file_id="fl1234567890123456789012",
            client=mock_client,
        )

        assert isinstance(result, FileInfo)
        assert result.name == "test.txt"


class TestGetFileLink:
    """Tests for get_file_link tool."""

    async def test_get_file_link(self, mock_client: AsyncMock) -> None:
        """Test getting file download link returns FileLink model."""
        mock_client.get_file_link.return_value = {
            "link": "https://mattermost.example.com/files/fl1234567890123456789012",
        }

        result = await files.get_file_link(
            file_id="fl1234567890123456789012",
            client=mock_client,
        )

        assert isinstance(result, FileLink)
        assert "fl1234567890123456789012" in result.link


class TestDownloadFile:
    """Tests for download_file tool."""

    async def test_writes_content_to_target_dir(self, mock_client: AsyncMock, tmp_path) -> None:
        """Downloaded bytes end up in a readable file below save_dir."""
        mock_client.get_file_info.return_value = make_file_info_data(name="screenshot.jpg")
        mock_client.download_file.return_value = b"binary-image-data"

        result = await files.download_file(
            file_id="fl1234567890123456789012",
            save_dir=str(tmp_path),
            client=mock_client,
        )

        written = Path(result.path)
        assert written.parent == tmp_path
        assert written.read_bytes() == b"binary-image-data"  # noqa: ASYNC240 — test assertion, not blocking I/O
        assert result.name == "screenshot.jpg"
        assert result.size == len(b"binary-image-data")

    async def test_same_name_from_different_files_does_not_collide(
        self,
        mock_client: AsyncMock,
        tmp_path,
    ) -> None:
        """Two screenshots both called Unbenannt.JPG must not overwrite each other."""
        mock_client.get_file_info.return_value = make_file_info_data(name="Unbenannt.JPG")
        mock_client.download_file.return_value = b"first"
        first = await files.download_file(
            file_id="aaaaaaaaaaaaaaaaaaaaaaaaaa",
            save_dir=str(tmp_path),
            client=mock_client,
        )

        mock_client.download_file.return_value = b"second"
        second = await files.download_file(
            file_id="bbbbbbbbbbbbbbbbbbbbbbbbbb",
            save_dir=str(tmp_path),
            client=mock_client,
        )

        assert first.path != second.path
        assert Path(first.path).read_bytes() == b"first"  # noqa: ASYNC240 — test assertion, not blocking I/O
        assert Path(second.path).read_bytes() == b"second"  # noqa: ASYNC240 — test assertion, not blocking I/O

    async def test_server_supplied_name_cannot_escape_target_dir(
        self,
        mock_client: AsyncMock,
        tmp_path,
    ) -> None:
        """A file name with path components stays inside save_dir."""
        mock_client.get_file_info.return_value = make_file_info_data(name="../../escaped.txt")
        mock_client.download_file.return_value = b"data"

        result = await files.download_file(
            file_id="fl1234567890123456789012",
            save_dir=str(tmp_path),
            client=mock_client,
        )

        assert Path(result.path).parent == tmp_path
        assert not (tmp_path.parent.parent / "escaped.txt").exists()


class TestDownloadPostFiles:
    """Tests for download_post_files tool."""

    async def test_downloads_every_attachment(self, mock_client: AsyncMock, tmp_path) -> None:
        """All file_ids of a post are fetched."""
        mock_client.get_post.return_value = {
            "id": "ps1234567890123456789012",
            "file_ids": ["aaaaaaaaaaaaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbbbbbbbbbbbb"],
        }
        mock_client.get_file_info.return_value = make_file_info_data(name="doc.pdf")
        mock_client.download_file.return_value = b"pdf-bytes"

        results = await files.download_post_files(
            post_id="ps1234567890123456789012",
            save_dir=str(tmp_path),
            client=mock_client,
        )

        assert len(results) == 2
        assert mock_client.download_file.await_count == 2
        assert all(Path(r.path).exists() for r in results)  # noqa: ASYNC240 — test assertion, not blocking I/O

    async def test_post_without_attachments_returns_empty(self, mock_client: AsyncMock, tmp_path) -> None:
        """A message without files yields an empty list, not an error."""
        mock_client.get_post.return_value = {"id": "ps1234567890123456789012", "file_ids": []}

        results = await files.download_post_files(
            post_id="ps1234567890123456789012",
            save_dir=str(tmp_path),
            client=mock_client,
        )

        assert results == []
        mock_client.download_file.assert_not_awaited()


class TestPostFiles:
    """Tests for post_files tool."""

    async def test_uploads_then_posts_with_file_ids(self, mock_client: AsyncMock) -> None:
        """Uploaded file IDs are attached to the created post."""
        mock_client.upload_file.return_value = {
            "file_infos": [make_file_info_data(file_id="fl1234567890123456789012")],
            "client_ids": [],
        }
        mock_client.create_post.return_value = make_post_data(
            message="Hier der Bericht",
            file_ids=["fl1234567890123456789012"],
        )

        result = await files.post_files(
            channel_id="ch1234567890123456789012",
            file_paths=["/path/to/report.pdf"],
            message="Hier der Bericht",
            client=mock_client,
        )

        assert isinstance(result, Post)
        mock_client.create_post.assert_awaited_once()
        assert mock_client.create_post.await_args.kwargs["file_ids"] == ["fl1234567890123456789012"]
