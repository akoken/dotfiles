# Source

Vendored from upstream at a pinned commit. Every file listed below was read in full before it was copied.

- Upstream repository: https://github.com/mengto/skills
- Author: Meng To (https://github.com/mengto)
- Pinned commit: `f83641b8d988b3fb63e20365fd3d47d9cb29dbb7`
- Upstream path: `agent-skills/3d/control-camera-lenses`
- Directory at the pinned commit: https://github.com/mengto/skills/tree/f83641b8d988b3fb63e20365fd3d47d9cb29dbb7/agent-skills/3d/control-camera-lenses
- Vendored on: 2026-12-14

## Files

Copied verbatim:

- `demo/assets/lens.js`
- `references/check-lens.cjs`

Copied with edits to `SKILL.md`, each one removing a reference to a file left out:

- Removed the "Open the lens study" link to `demo/index.html`.

Left out:

- `demo/index.html`, `demo/study.js`, `demo/PROMPT.md`, `demo/preview.jpg`, `demo/assets/three.min.js` and `demo/assets/THREE-LICENSE.txt`; the skill text linked `demo/index.html` as the lens study
- `agents/openai.yaml` (Codex display metadata)

## Notes

- `references/check-lens.cjs` and `demo/assets/lens.js` are kept: the skill text links `demo/assets/lens.js` and tells the agent to run `node references/check-lens.cjs`, which loads that file.

## License

Upstream is MIT-licensed (Copyright (c) 2026 Meng To). The license text at
https://github.com/mengto/skills/blob/f83641b8d988b3fb63e20365fd3d47d9cb29dbb7/LICENSE
is included verbatim as `LICENSE` in this directory, as the MIT License requires
the copyright and permission notice to accompany copies.

To update, re-fetch the upstream path at a newer commit, read every file again,
and update the pinned commit, file lists and date above.
