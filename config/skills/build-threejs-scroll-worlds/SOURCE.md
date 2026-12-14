# Source

Vendored from upstream at a pinned commit. Every file listed below was read in full before it was copied.

- Upstream repository: https://github.com/mengto/skills
- Author: Meng To (https://github.com/mengto)
- Pinned commit: `f83641b8d988b3fb63e20365fd3d47d9cb29dbb7`
- Upstream path: `agent-skills/web-design/build-threejs-scroll-worlds`
- Directory at the pinned commit: https://github.com/mengto/skills/tree/f83641b8d988b3fb63e20365fd3d47d9cb29dbb7/agent-skills/web-design/build-threejs-scroll-worlds
- Vendored on: 2026-12-14

## Files

Copied verbatim:

- `references/kage-anatomy.md`
- `references/quality-and-qa.md`
- `references/realtime-architecture.md`
- `references/scroll-conductor.js`
- `references/world-bible.md`

Copied with edits to `SKILL.md`, each one removing a reference to a file left out:

- Unlinked "Kage demo" (the link pointed at `demo/index.html`).

Left out:

- `demo/` (`index.html` of about 239 KB, `PROMPT.md`, `preview.jpg`, `three.min.js`, `fonts.css`, WebP artwork); the skill text linked `demo/index.html`, and `references/kage-anatomy.md` still describes the bundled demo in prose
- `agents/openai.yaml` (Codex display metadata)

## Notes

- `scroll-world-storytelling` and `scroll-scrubbed-visual-sequence` are named as routing targets; they are not vendored here.

## License

Upstream is MIT-licensed (Copyright (c) 2026 Meng To). The license text at
https://github.com/mengto/skills/blob/f83641b8d988b3fb63e20365fd3d47d9cb29dbb7/LICENSE
is included verbatim as `LICENSE` in this directory, as the MIT License requires
the copyright and permission notice to accompany copies.

To update, re-fetch the upstream path at a newer commit, read every file again,
and update the pinned commit, file lists and date above.
