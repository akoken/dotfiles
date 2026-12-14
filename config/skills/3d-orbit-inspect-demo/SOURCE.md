# Source

Vendored from upstream at a pinned commit. Every file listed below was read in full before it was copied.

- Upstream repository: https://github.com/mengto/skills
- Author: Meng To (https://github.com/mengto)
- Pinned commit: `f83641b8d988b3fb63e20365fd3d47d9cb29dbb7`
- Upstream path: `agent-skills/3d/3d-orbit-inspect-demo`
- Directory at the pinned commit: https://github.com/mengto/skills/tree/f83641b8d988b3fb63e20365fd3d47d9cb29dbb7/agent-skills/3d/3d-orbit-inspect-demo
- Vendored on: 2026-12-14

## Files

Copied verbatim:

- `SKILL.md`
- `demo.html`

Left out:

- `PROMPT.md`, `preview.jpg`, `preview-full.jpg` (not mentioned by the skill text)
- `agents/openai.yaml` (Codex display metadata)

## Notes

- `demo.html` is kept because the skill text tells the agent to reuse its functions. Opened in a browser, it loads `three@0.169.0` from unpkg.com and fonts from Google Fonts.
- `3d-virtual-tour` is named as a neighbouring workflow; it is not vendored here.

## License

Upstream is MIT-licensed (Copyright (c) 2026 Meng To). The license text at
https://github.com/mengto/skills/blob/f83641b8d988b3fb63e20365fd3d47d9cb29dbb7/LICENSE
is included verbatim as `LICENSE` in this directory, as the MIT License requires
the copyright and permission notice to accompany copies.

To update, re-fetch the upstream path at a newer commit, read every file again,
and update the pinned commit, file lists and date above.
