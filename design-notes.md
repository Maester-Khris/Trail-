# Trail UI Design Notes

## Stance
- **Home (landing)**: Clear editorial clarity using Maedeh's palette and typography (`room/mockup/styles.css`). Direct headline, plain-English privacy promise, one primary CTA ("Open live test"), honest limits visible.
- **App tabs (Live Test, Directory, Checkup & Letter, Tutorials)**: Calm tool — receding chrome, single `--accent` (`#1553a0`) reserved for the one primary action in view, tabular numbers for counts and dates, restrained transform/opacity motion.

## Design System Inherited
- Reuses Maedeh's exact palette and type from `room/mockup/styles.css`:
  - `--bg: #f7fafc`, `--card: #ffffff`, `--ink: #172c43`, `--muted: #4b5e70`, `--line: #d3e1ea`, `--accent: #1553a0`, `--accent-dark: #0b3d7c`, `--warn-bg: #fff8e6`, `--warn-line: #f0c36a`, `--pill: #e8f2fc`, `--pill-ink: #15487f`.
  - System sans stack (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`) for zero external font requests (strictly local/offline). `lint.py` warns on system body font; kept intentionally because offline operation and Maedeh's existing stylesheet forbid external font fetches.

## References (`$SKILL/refs/`)
- **stripe-1.png**: Borrow generous breathing room around the hero statement and crisp separation between primary and secondary actions. Will not copy decorative multi-colour mesh gradients or marketing logo strips.
- **linear-1.png**: Borrow structured top navigation and flat, border-quiet inspector rows inside main work surfaces (no card-inside-card boxes). Will not copy dark-mode neon chrome.
- **notion-1.png**: Borrow restrained typography hierarchy and direct plain-language framing above the interactive workspace. Will not copy full-bleed decorative hero photography.

## Signature Interaction
- **Sniffer-to-Launch 2-step arming flow** on the Live Test tab: user explicitly arms the local request sniffer (mimicking turning on a browser extension), which reveals the armed status badge and enables "Launch browsing check", then streams live site progress and evidence chains (`Observed -> Observed -> Sourced -> Sourced -> Unverified`) as they build.

## Evaluation Round 1 (Self-evaluated against `evaluator.md`)
- **Evaluator**: Builder agent (self-evaluation, single round per prompt limit).
- **Problems found & fixed**:
  1. Mobile `390px` horizontal overflow (`43px`) on Live Test third-party table -> added `overflow-x: auto` on `#tp-table-wrap`, `min-width: 0` on `.flat-panel`, and `word-break: break-word` on `td code`.
  2. `select#run-mode` and `.skip-link` height slightly under `44px` on `390px` -> set `min-height: 44px`.
  3. Sniffer switch pill wrapped into 2 lines and squeezed `.switch-track` on `390px` -> added `flex: none` on `.switch-track` and tightened armed label to `"Sniffer armed — watching"`.
  4. Mobile header badge stacked awkwardly below the 5 tabs -> grouped `.brand` + `.site-badge` in row 1 (`order: 2` on `.nav-bar`) to tighten mobile header height.
  5. Home hero had 3 bordered buttons competing -> kept 2 action buttons (`Open live test ->`, `Browse broker directory`) and moved Maedeh's static mockup link to a quiet inline link below.
- **Lint status**: `0 FAIL` across static check and 1440px/390px browser checks (only expected WARN for Maedeh's system font stack).
