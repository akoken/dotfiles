# Targeted visual verification

Choose from reachable effects, including changes to data, strings, state or styling
consumed by a view. Follow the review protocol's execution and authorization boundaries.
Declare the visual stage before running it. No visible effect means not_applicable with
the inspected caller evidence. Do not start browsers for unrelated changes.

## Pick the smallest useful check

- Web view or interaction: use the project's pinned Playwright setup or an existing
  equivalent. Open the affected route and exercise the changed task with deterministic
  data. Check the relevant narrow and normal widths, keyboard focus, visibility,
  overflow and the action's result. Include loading, empty, error and recovery states
  only where affected. Compare the changed region at merge-base and head or against an
  approved reference under matching browser, fonts, scale, viewport and motion settings.
  Inspect the actual images and explain intended differences. Never bless a new baseline
  automatically. A screenshot alone cannot establish that a control works.
- Stateful flows: when supported and useful, add a bounded Bombadil run against a specific
  invariant, such as preserving a saved selection after back navigation. Restrict actions
  to the local fixture. Save the violating trace and inputs. Replay the smallest sequence
  on head and compare with base. Distinguish divergence from a verified failure. An
  exploration that finds nothing does not replace the deterministic task check.
- Terminal UI: use the project's PTY harness or a compatible Bombadil terminal runner.
  Exercise actual key sequences at relevant narrow and normal column counts. Compare
  screen states, wrapping, navigation, selection and focus after resize. A browser
  screenshot is insufficient terminal evidence.
- Other surfaces: use a supported native harness or a permitted manual comparison and
  state what remains unverified. Never silently substitute a different platform.

## Bound the run and report evidence

Use only inspected local commands, disposable state and synthetic accounts/data. No live
endpoints, credential reuse, destructive actions, uploads or automatic installations.
Prefer the project's limits. Otherwise use one worker and at most five minutes total
including startup and exploration. Stop on budget exhaustion and preserve partial evidence.

Record the surface, revision, tool/version, viewport or terminal size, data, steps, expected
and observed behavior, evidence references and limits. Keep images and traces redacted and
local. Admit an unintended, reproduced user impact through the ordinary decision pipeline.
A pixel difference or an unconfirmed exploration result alone creates no blocker.

An explicit requirement or policy makes this stage required. Supply the visual check at
the current head as well as any separately named project checks. If unavailable or incomplete,
keep the gate unresolved. An optional unavailable tool can be skipped with its reason and
attempted alternative. Any material unanswered question still needs a material gap.
