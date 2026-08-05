# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.0+mindfield.2] - 2026-08-05

### Added
- `download_file` tool: fetches an attachment to the local filesystem and
  returns the path, so screenshots, PDFs and spreadsheets sent in a chat can
  actually be opened. Until now the server could only upload.
- `download_post_files` tool: downloads every attachment of one message in a
  single call.
- `post_files` tool: uploads local files and posts them in one step, which is
  the usual way to send an image or a generated report into a channel.
- Companion client method `MattermostClient.download_file(file_id)` returning
  raw bytes.
- Interactive message actions: `AttachmentAction`, `AttachmentActionIntegration`
  and `AttachmentActionOption` models plus an `actions` field on `Attachment`.
  Readers can answer a message with a button or a dropdown instead of typing;
  the click reaches an integration endpoint.

### Changed
- Error mapping split out of `_handle_response` into `_raise_for_error_status`
  so binary responses get the same error handling without JSON parsing.
- Downloaded files are prefixed with the first 8 characters of the file ID.
  Attachments frequently share a name (screenshots are all `Unbenannt.JPG`)
  and would otherwise overwrite each other.

### Fixed
- Tool registry guards in the test suite were still at 37 tools and did not
  know `create_group_channel` from the previous fork commit, leaving four
  tests red. Registry now covers all 41 tools.

## [0.4.0+mindfield.1] - 2026-05-07

Mindfield-Fork von cloud-ru-tech/mcp-server-mattermost@v0.4.0.

### Added
- New `create_group_channel` tool: opens or fetches a group direct message
  channel for 3-7 users (Mattermost API `POST /api/v4/channels/group`).
  Mirrors the existing `create_direct_channel` pattern. Required for
  cross-team broadcast use cases (e.g. ad-hoc DM to multiple colleagues).
- Companion client method `MattermostClient.create_group_channel(user_ids)`.

### Changed
- Local version identifier `+mindfield.1` (PEP 440) to mark the fork.

## [0.4.0] - 2026-03-24

### Breaking Changes
- Renamed `list_channels` tool to `list_public_channels` — same behavior, clearer name

### Added
- New `list_my_channels` tool: returns channels the authenticated user belongs to
  (public, private, DM, group) with optional `channel_types` filter
- Per-client token authentication: `MATTERMOST_ALLOW_HTTP_CLIENT_TOKENS` env var enables
  HTTP clients to pass their own Mattermost token via `Authorization: Bearer <token>`.
  The token is validated against the Mattermost API (`GET /api/v4/users/me`) on each
  connection. When disabled (default), the server uses `MATTERMOST_TOKEN` from environment.
- `MattermostTokenVerifier` class (`auth.py`): custom FastMCP 3 `TokenVerifier` that
  validates Mattermost bearer tokens and injects them into the request context.

### Fixed
- Suppress `KeyboardInterrupt` traceback on server shutdown
- Added `wsproto` to dependencies (required for WebSocket transport)

## [0.3.0] - 2026-02-25

### Changed

- **BREAKING:** Migrated from FastMCP 2 to FastMCP 3
  - Tool registration: `@mcp.tool()` → `@tool()` from `fastmcp.tools`
  - Auto-discovery via `FileSystemProvider` replaces manual tool imports
  - Lifespan uses `@lifespan` decorator from `fastmcp.server.lifespan`
  - DI providers moved from `server.py` to new `deps.py` module
  - Removed `# type: ignore[arg-type]` — FastMCP 3 has proper DI typing

## [0.2.0] - 2026-02-09

### Added

- Tool capability metadata (`read`, `write`, `create`, `delete`) for agent-based tool filtering

### Fixed

- Lifespan context manager now uses try/finally for reliable resource cleanup
- Added retry logic to `upload_file` method
- Parse HTTP-date format in Retry-After header (previously caused ValueError)

### Changed

- Refactored MattermostClient: DRY HTTP logging, improved error diagnostics, unified retry logic
- Migrated documentation hosting to Read the Docs
- Added best practices guide, usage examples with screenshots, and scenario prompts
- New project icon replacing ASCII-art logo

### Tests

- Added unit tests for bookmarks tools

## [0.1.3] - 2026-02-05

### Fixed

- Logo now displays correctly on PyPI (use absolute URL)

## [0.1.2] - 2026-02-05

### Changed

- Migrated repository to cloud-ru-tech organization
- Updated all documentation URLs to new GitHub org

## [0.1.1] - 2026-02-03

### Changed

- Reorganized README for better discoverability
- Added Quick Start page with tabbed installation instructions
- Clarified healthcheck behavior for stdio mode in documentation

### Removed

- Removed unused requirements.txt file

## [0.1.0] - 2026-02-02

### Added

- Initial release
- MCP server for Mattermost with 36 tools across 7 categories
- Channel management (list, create, join, leave, members)
- Message operations (post, search, edit, delete)
- Rich message attachments (Slack-style) with colors, fields, and images
- Reactions and pins
- Thread support
- User and team information
- File upload and download links
- Channel bookmarks
- Async HTTP client with retry and rate limit handling
- Docker support (stdio and HTTP modes)
