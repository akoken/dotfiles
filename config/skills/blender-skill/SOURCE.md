# Source

[Upstream blender-skill 0.32.0](https://github.com/kajisho5/blender-skill/tree/66499f34952003fe5ab794c0886d300caebf76fa) by kajisho5, vendored 2026-12-20 under the included MIT license.

The runtime includes `scripts/` except for the development utilities in `scripts/dev/`, `references/` and `mcp/server.py`. The environment doctor imports that module for the tool inventory. No third-party MCP server is registered.

The local SKILL.md narrows the trigger to asset processing, distinguishes the Blender Lab integration, drops a roadmap reference and uses a directory instead of a glob for the resource check. When updating, compare the runtime files against the pinned source and keep these local changes.
