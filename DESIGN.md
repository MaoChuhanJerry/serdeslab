# Design notes

The site is a signal bench at night. The eye diagram is the instrument, the star field is the window behind it, and the visitor's hand supplies the sampling clock. That image drives the visual and interaction decisions below.

The page lives in `docs/` and is meant for GitHub Pages. Every number it shows comes from the Python package, through `docs/data/lab.json`, the sweep CSV, or the design search data. This file records the tokens, motion, accessibility work, and where each shipped raster came from.

## Direction

The page had to avoid two common shapes: a dark SaaS hero with a gradient and a row of badges, and a page that simply frames a screenshot of an oscilloscope. It also had to avoid the usual AI-page habits: decorative cards, glass panels, glowing borders, all-caps eyebrows above every heading, numbered sections with no meaning, and stock phrases in the copy.

The replacement is an observatory plate that turns into a working bench. The first viewport pairs a large, tightly tracked wordmark with an eye diagram drawn over the GalaxyJS star field. The next section puts the visitor in control of the sampling offset and the equalization stage. The rest of the page explains the signal path, shows where the link runs out of margin, then turns the map around: given a target SER, which CTLE/FFE settings are enough, and which of those are not dominated. Finally it points back to the command that produced the data.

What is on the page is the result of a choice. There are no cards, no rounded panels, no gradient text, no glass blur, no icon set, and no stock imagery. Rules are hairlines. Corners are square. Color is reserved for the three signal stages, the live SER readout, and the pass/fail fold of the design map. The type does the structural work.

## Tokens

### Color

| Token | Value | Role |
|---|---|---|
| `--ink` | `#071225` | Page field |
| `--ink-deep` | `#040b18` | Terminal, footer |
| `--ink-panel` | `#050f20` | Lab and field sections |
| `--ink-plot` | `#030c1b` | Plot background |
| `--paper` | `#ece7da` | Primary text |
| `--muted` | `#aeb6c8` | Secondary text |
| `--faint` | `#8591a9` | Captions, axis labels, small print |
| `--mint` | `#7bf1dc` | Equalized stage, primary action, live value |
| `--amber` | `#f5b65c` | Raw channel |
| `--violet` | `#b3a1ff` | CTLE |
| `--rule` / `--rule-strong` | `rgba(236,231,218,.15)` / `.28` | Hairlines |

Contrast was measured against `--ink`: paper 15.16:1, muted 9.20:1, faint 5.90:1, mint 13.77:1, amber 10.45:1, violet 8.43:1. Small text uses paper, muted or faint, all above 4.5:1. Stage colors are also carried by the stage labels and the selected radio state, so color is not the only cue.

### Type

All three families are self-hosted under the SIL Open Font License, with the license texts in `docs/fonts/`.

| Family | Files | Role |
|---|---|---|
| Bricolage Grotesque | `BricolageGrotesque.ttf` | Display: wordmark, h1, h2, h3, figures in the model chain |
| Familjen Grotesk | `FamiljenGrotesk.ttf` | Prose, labels, buttons |
| Azeret Mono | `AzeretMono.ttf` | Measurements, axis text, terminals, small data labels |

- Hero: 650 weight, `clamp(3.7rem, 7.2vw, 6rem)`, line-height 0.86, tracking −0.04em. The 6rem cap keeps the wordmark inside the first viewport at 1440.
- Section headings: 600 weight, `clamp(2.7rem, 4.3vw, 4.6rem)`, line-height 0.95, tracking −0.035em. On narrow screens the sizes step down through the media queries.
- Prose: 1.05rem / 1.65, with a 31ch hero ledge, 46ch field copy, and 48ch section decks. Long technical copy stays in the 45–70ch range.
- Data: Azeret Mono at 11 px inside canvas plots, 0.75–0.86rem in readouts and metadata. Numerals are tabular in the readouts.

### Space and shape

- Horizontal padding: `clamp(1.25rem, 3.6vw, 4.5rem)`. Content cap: 1680px.
- Section padding: `clamp(5.5rem, 11vw, 10rem)`.
- Lab columns above 1120px: 0.8fr controls, 1.5fr eye, 1fr bathtub, with 1–2.5rem gaps.
- Radii: 0 on panels and charts. The favicon and brand mark are the only rounded shapes.
- Borders are 1px, never decorative side bars. Shadows are not used. Focus rings are 2px mint with a 4px offset.
- Layout breakpoints: 1120 (lab reflows and controls become a two-column block), 960 (single-column hero and section heads), 700 (single-column lab; terminal wraps), 440 (single-column model chain).

## Page structure

| Section | Job | Key elements |
|---|---|---|
| Hero | Show the claim and the instrument | Wordmark, one lede, two actions, a signal/rate/pattern meta row, raw + equalized eye over the star field |
| Lab | Let the visitor change one thing | Stage radios, sampling-offset slider, live Gaussian SER, measured SER / eye height / eye width, eye plot, bathtub |
| Model | Explain the signal path and its limits | Six-step chain, then a two-column "what it leaves out" block |
| Field | Show where the design fails | Live 5 × 4 bandwidth/SNR heat map drawn from the CSV, pointer/tap readout, 20-value disclosure table, static fallback plate, CSV link, assumptions |
| Design | Turn the forward map into a design choice | Target SER fieldset, live 7 × 8 CTLE/FFE pass map with solid/hatched cells and a key, pointer/tap readout, dynamic frontier answer, Pareto frontier list, 56-candidate disclosure table, desktop and mobile fallbacks, 1e-12 CSV link, assumptions |
| Run | Point back to the code | Install commands with a copy button, repository and README links |
| Footer | Credit the assets | Author links, GalaxyJS, typefaces, license details, no tracking |

The lab and the design explorer are the Operate sections. The lab starts on the equalized stage at offset 0, so the first state shows the open eye and the lowest SER. Changing the stage updates the eye, the bathtub emphasis, the live SER, the measured SER, eye height and eye width together. Moving the offset updates the eye cursor, the bathtub marker, the live SER and the slider's `aria-valuetext`. The design explorer starts at target SER `1e-12`, where 12 of 56 candidates pass and the frontier is a single 5-tap FFE with no CTLE peaking. Moving the target redraws the pass map, updates the count and frontier list, and rewrites the pass column of the candidate table.

## Motion

Motion is there to make the data feel live, not to fill space.

- GalaxyJS renders a starfield in a WebGL2 canvas behind the hero. The site uses `speed: 0.16`, `exposure: 0.52`, `twinkle: 0.9` and `interactive: false`. CSS dims it (`saturate(.62) brightness(.7)`) and masks the bottom edge into the page field. The library checks `prefers-reduced-motion` and stops its animation.
- On first load, the hero draws the graticule and labels first, then reveals the raw and equalized traces from left to right over 1.5 seconds with a cubic ease-out. The cursor is drawn at the end. The reveal runs once and is skipped under reduced motion.
- Hover and focus transitions are 180ms. Smooth scrolling is enabled for anchor links.
- `prefers-reduced-motion` disables the trace reveal and the CSS transitions and turns off smooth scrolling.

The lab and the design explorer do not animate their data changes. Dragging the slider redraws the cursor and bathtub marker directly; the stage switch redraws a pre-rendered trace layer. Changing the target redraws the pass cells and moves the frontier outline; hovering or tapping a design cell draws a mint outline and updates the readout.

## States

- Initial loading: controls are present but disabled; the lab status says "Loading the eye data…"; the design target chips are disabled and its answer says "Loading the design search…"; the canvases are empty over the plot background. The hero canvas is transparent over the star field.
- Ready: lab controls enable, labels take the stage colors, the live SER appears, and the status names the symbol and trace counts. The design target chips enable, the pass map draws, the dynamic answer, pass count and frontier list fill in, the key is visible, the 56-row table becomes available, and the readout shows its hint.
- Data error: each data source owns its failure state. A failed lab request marks the hero and lab chart shells and shows the Python-generated fallback figures, with a message naming `data/lab.json` and the local-server command. A failed sweep request marks only the field shell and shows its static plate. A failed design request marks only the design shell, shows the static 1e-12 pass map, disables the target chips, hides the answer and frontier heading, empties the frontier list and table, and names `data/design.json` in the status. The status regions use `role="status"`.
- Empty design result: if a target has no passing candidate, the answer says no point passes, the summary states the empty count, the frontier list shows "No passing point in this grid.", and every table row reads "miss". The five shipped targets all have passing candidates; the state is covered for custom data.
- No JavaScript: the `no-js` class hides the canvases, lab controls, design target chips and design result/table, and shows the static figures including the desktop or mobile design pass map and its key. The inline head script removes `no-js` and adds `js` before first paint.
- Copy: the button writes the terminal commands to the clipboard and shows "Copied" in a status element; a fallback path uses `execCommand` when the async clipboard is unavailable.
- Focus: links and buttons use `:focus-visible`; the stage, design target and design table summary all use native focusable controls; the radio chips show a ring through `:has(input:focus-visible)`; the range thumb has its own focus ring.

## Responsive behavior

- At 1440 the hero is a 12-column composition: copy on columns 1–5, eye on 7–12. The chart is inset from the page edge so the 0.5 UI tick is not clipped.
- Between 960 and 1120 the hero remains two-column and the lab moves under a full-width control block. At 960 and below the hero stacks and the plot follows the copy.
- At 768 the lab controls use two columns and the eye and bathtub sit side by side. The tables and terminal use their own scroll or wrap behavior rather than widening the page.
- At 390 the hero, lab, model, field, design and run sections are single-column. The Design nav link stays visible so the new section is reachable from the phone menu. The design target chips fit on one row, and the design map drops its cell annotations, so hatched fail cells and the frontier outline carry the encoding alongside the key, answer and table. The 56-row table is uncapped once opened, which makes the page tall while it is open; the disclosure is closed by default. The model chain becomes a vertical list at 440 and below. The terminal wraps its commands at 700 and below.
- Charts redraw on content-box changes through `ResizeObserver`; there is no horizontal page overflow at 1024, 768 or 390.

## Accessibility

- Semantic landmarks: `header`, `main`, sections with accessible names, `footer`. The skip link jumps to `#lab`.
- The stage selector is a fieldset with a legend and native radio inputs. The offset control is a range input with a visible label, an output, a scale, and a hidden description; its `aria-valuetext` includes the current SER. The live SER output is labeled by its caption.
- The design target selector is a fieldset with a legend and native radio inputs; the target chips are 44px tall, and the selected state carries a border, text color and background tint as well as the radio state. The dynamic answer and pass count sit in a single `role="status"` region, the frontier is a list, and the 56-candidate disclosure table gives every cell's CTLE, FFE, Gaussian SER, measured SER and pass flag in text. The table updates with the target, and its summary toggles between "Show all 56 candidates" and "Hide all 56 candidates".
- Canvases are `role="img"` with labels that update when the stage, offset or design target changes. The design canvas names the target, the pass count, the frontier count and the solid/hatched encoding, and is described by the live answer and summary. Fallback images have descriptive alt text; the design fallback is a `<picture>` that swaps to a 390px capture below 700px.
- Status and copy feedback use `role="status"` / `aria-live="polite"`.
- Text contrast is 5.9:1 or better against the field. Controls and focus rings use the palette's brighter colors. The selected stage is marked by the radio state, the label color and the dot, not color alone.
- Motion follows `prefers-reduced-motion`. The no-JS path remains readable and shows the static plots.
- Supporting text uses a 12px floor and canvas ticks use 11px. Stage rows, the slider, the center button, the terminal copy button, the design target chips and the main links have 44px touch areas; the inline nav and hero links use an expanded hit area that leaves the typography unchanged. The live field map omits cell numbers when they would be too small to read and keeps the axes, colorbar labels and CSV link. The design map also drops its cell values on narrow charts and keeps the target, frontier, readout, table and CSV.
- The field canvas has a descriptive label; its values are available in the disclosure table and the linked CSV. The cell readout is visual, and the table covers keyboard and screen-reader access.
- The design pass map never relies on color alone for the result. Passing cells are solid teal with ink labels; failing cells are dark brown with an amber hatch and paper labels; the frontier has a bone outline, a named list and a key. Cell labels are Gaussian-fit SER; hover or tap reads both SER values and the pass state, and each candidate's pass flag is text in the table. The pass ramp runs from `#2b8f86` to `#7bf1dc` (ink contrast 4.79:1 to 13.77:1) and failing cells stay between `#241a14` and `#553d2b` (paper contrast 13.80:1 to 8.14:1), so the small labels clear 4.5:1 at every target. The brightening by margin is documented in the caption: brighter teal means farther inside the target.

## Copy

Reader-facing page and README text was edited against the Humanizer patterns: plain claims, few dashes, no staged openers, no one-line verdicts, no forced triads, no decorative bold labels, no stock words such as "robust", "seamless" or "showcase". The site uses the same voice as the README. Technical terms are kept where they help the reader, and assumptions are stated next to the numbers they affect.

The design copy names the fixed channel and target, the pass rule, the standard dominance definition and the 24,000-symbol grid. It says the frontier ranks cost, not margin, and warns that a 1e-12 pass is Gaussian-fit-led because 12,000 held-out symbols cannot resolve it; it also states the model's CTLE noise penalty and the 24 dB counter-case. The answer line is generated from the current frontier rather than a fixed conclusion, so at 1e-12 it reads "the frontier is one point: 5-tap FFE" and at 1e-4 it names the two points. It does not call the frontier a global optimum.

## Data pipeline

- `serdeslab demo` produces the five README PNGs. The committed PNGs match a fresh run byte for byte.
- `python scripts/build_site_assets.py` builds `docs/data/lab.json`, `docs/data/sweep_pam4.csv`, `docs/data/design.json`, `docs/data/design_pam4.csv`, `docs/images/sweep_pam4.png`, `docs/images/sweep_pam4_plate.png` and the WebP conversions. It uses the package's own `build_lab_dataset`, `sweep_link`, `design_link` and `plot_sweep`.
- `node site-tests/capture-design.mjs` opens the built page, waits for the live design map at target `1e-12`, and screenshots the canvas at 1440px and again at 390px to `docs/images/design_pam4.png` and `design_pam4_mobile.png`. `python scripts/build_site_assets.py --only-webp` converts those PNGs to the desktop and mobile WebPs. The screenshots are used only as fallbacks; the live map is always drawn from `design.json`.
- The live field map draws from `docs/data/sweep_pam4.csv` on a canvas. It shows raw SER values in the cells and on the colorbar, with a log color mapping. Cell annotations are omitted when the cells are too narrow; the axes, colorbar and CSV link remain. A pointer or tap highlights the cell and updates a one-line readout, and a disclosure table lists all 20 values for keyboard and screen-reader access. The static WebP plate is the fallback for a failed request or disabled JavaScript.
- The design map draws from `docs/data/design.json` on a canvas. It searches CTLE peaking 0–12 dB in 2 dB steps and FFE length 0–7 taps at the demo channel, with 24,000 symbols, 32 samples/UI, 12,000 held out, 61 bathtub offsets, seed 7, no DFE and target `1e-12` for the stored eye-width values. The design grid now matches the lab's symbol length and sampling; the field sweep keeps its quicker 6,000-symbol / 16-sample grid. A candidate passes when measured SER and Gaussian-fit SER are both at or below the selected target; a passing candidate is on the Pareto frontier when no other passing candidate uses no more CTLE peaking and no more FFE taps, with at least one strictly lower. The frontier is over those two cost axes only. The page offers targets `1e-3`, `1e-4`, `1e-6`, `1e-9` and `1e-12`; it computes the pass state, frontier, dynamic answer and table from the stored metrics, so the target controls need no new server or data file.
- The pass map's fill encodes margin within the pass or fail side: solid teal for pass (brighter is farther inside the target), dark brown with an amber hatch for fail, and a bone outline for the frontier. The fill ramps were checked against the label colors: pass labels use `#071225` on `#2b8f86`–`#7bf1dc` (4.79:1–13.77:1), fail labels use `#ece7da` on `#241a14`–`#553d2b` (13.80:1–8.14:1). All cells clear 4.5:1. The key lists the three encodings, and the disclosure table and CSV cover the values in text.
- At `1e-12` the frontier is one point, 0 dB CTLE with a 5-tap FFE; at `1e-4` it is CTLE 4 dB or a 3-tap FFE; at `1e-3` CTLE 2 dB + 2-tap FFE joins those two. Counts are seed-7 counts with 12,000 held-out symbols. Across seeds 7–10 the frontier was unchanged at all five targets; the `1e-3` pass count ranged from 47 to 49. The static fallbacks are fixed at `1e-12`; the CSV is written at `1e-12` and includes pass and frontier flags; the live table follows the selected target.
- The lab dataset is the demo PAM4 link: 112 GBd, PRBS15, 24,000 symbols, 32 samples/UI, channel bandwidth 0.35× baud, 30 dB SNR, CTLE 6 dB and a 7-tap FFE, seed 7. Each stage has 1,000 folded traces with 65 UI points, and the bathtub has 201 offsets from −0.5 to +0.5 UI. The target SER is `1e-12`.
- The sweep uses channel bandwidth 0.20–0.40× baud and SNR 20–32 dB, 6,000 symbols, 16 samples/UI, 61 bathtub offsets and target `1e-12`; CTLE 6 dB and 7-tap FFE stay fixed. The site plate uses the untitled branch of `plot_sweep`.

## Raster provenance

| File | Source |
|---|---|
| `eye_pam4_compare.png`, `eye_pam4_stages.png`, `bathtub_pam4.png`, `eye_nrz_compare.png`, `bathtub_nrz.png` | `serdeslab demo` with defaults (24,000 symbols, 32 samples/UI, seed 7, target 1e-12, 201 offsets, 160 dpi). Fresh output matched the committed files. |
| `eye_pam4_compare.webp`, `eye_pam4_stages.webp`, `bathtub_pam4.webp` | WebP conversions of the PNGs above, max 1600px wide, quality 82, written by `scripts/build_site_assets.py`. |
| `sweep_pam4.png` | Titled sweep plate from `scripts/build_site_assets.py` at the grid above. |
| `sweep_pam4_plate.png`, `sweep_pam4_plate.webp` | Untitled version of the same sweep. The WebP is the fallback for the live field map, and the PNG is its source. |
| `design_pam4.png` | Canvas screenshot of `#design-map` at target `1e-12`, 1440px viewport, device-pixel-ratio 2, captured by `site-tests/capture-design.mjs` with Chrome and Playwright. No overlays or retouching. |
| `design_pam4.webp` | WebP conversion of the PNG above, written by `scripts/build_site_assets.py`; desktop fallback for the live design map. |
| `design_pam4_mobile.png`, `design_pam4_mobile.webp` | The same canvas at 390px, where cell labels are omitted; `capture-design.mjs` captures the PNG and the build script converts it. The `<picture>` fallback switches to it below 700px. |
| `tx_ffe_pam4.png` | Raw channel vs 3-tap transmitter FFE eye comparison from `scripts/build_tx_ffe_demo.py` at the demo channel, 24,000 symbols, 32 samples/UI, 30 dB SNR, no receiver equalization. |
| `site-card.png` | A 1200×630, device-pixel-ratio 1 screenshot of the built page captured with Playwright and Chrome. No overlays or retouching. |
| `docs/data/lab.json` | `scripts/build_site_assets.py` via `build_lab_dataset`. |
| `docs/data/sweep_pam4.csv` | `scripts/build_site_assets.py` via `sweep_link`. |
| `docs/data/design.json`, `docs/data/design_pam4.csv` | `scripts/build_site_assets.py` via `design_link`; 56 candidates at target `1e-12`. |

## Assets and licenses

- GalaxyJS 4.0.0, MIT, pinned at commit `55c33efb1d4992a23a47aa6346c9fbe0125dff18`. The vendored bundle, license and source note are in `docs/vendor/galaxy/`. The page uses the WebGL2 starfield scene; the optional three.js scenes in the library load three from a CDN, and the page does not open that path. The browser check confirms that no third-party requests are made.
- Bricolage Grotesque, Familjen Grotesk and Azeret Mono, SIL OFL 1.1. Font files and license texts are in `docs/fonts/`.
- All charts, the star field, the canvas drawing, the favicon and the page layout are generated or written for this project. No stock photography or AI-generated imagery is used.
- Playwright and `playwright-core` are used for verification only.

## Process and verification

The first pass followed the [Impeccable](https://github.com/pbakaus/impeccable) new-work and craft-floor guidance; at that time the context/seed engine was not installed, so the direction contract was written directly. This pass loaded the Impeccable context and craft-floor for the existing surface and added the design explorer inside the established direction. The README was edited with the [Humanizer](https://github.com/blader/humanizer) patterns.

- Python: 86 tests pass on Python 3.10. The suite covers the model, transmitter FFE, sweeps, design search and Pareto frontier, duplicate-axis normalization and empty frontiers, lab and design data, CLI, site assets and the data in `docs/`.
- Browser: 134 checks pass in Chrome via Playwright against a local server. The checks cover data loading, stage and offset changes, canvas redraws, the live field map and its readout/table, design target changes by pointer and keyboard, pass counts, the dynamic frontier answer, pass-map key, the Pareto frontier, the design hover readout, the 56-row candidate table and disclosure label, the copy button, accessible names and labels, the absence of third-party requests, layout and control targets at 1024 / 768 / 390, reduced motion, failed lab/sweep/design requests and the no-JS path.
- Screenshots were reviewed at 1440×900, 1024×900, 768×900 and 390×844, with the design panel checked at 1440 and 390, at the `1e-4` target as well as the `1e-12` default, and with the candidate disclosure open at 1440. The page has no horizontal overflow at those widths, and chart heights stay bounded at the narrow breakpoints.
- The README numbers match the demo run and the committed site data.
- After the Pages build completed, the deployed page at [maochuhanjerry.github.io/serdeslab](https://maochuhanjerry.github.io/serdeslab/) was opened in Chrome. The design map reached ready, the default answer named the single 5-tap frontier point, switching to `1e-4` returned 39 of 56 passing and two frontier points, the candidate table had 56 rows, and there were no console errors, failed requests or third-party origins.
- CI: `.github/workflows/ci.yml` runs the Python suite on Python 3.10, 3.12 and 3.13, and the browser checks on Ubuntu with its preinstalled Chrome. The GitHub Pages build from `main` / `docs` completes, so the page is live. Local runs use the commands in the README.
- The transmitter FFE was added after the browser pass. The README raw-channel comparison is rebuilt with `python scripts/build_tx_ffe_demo.py`; the browser lab keeps the transmitter unshaped and says so in its limits.

## Verdict

The page keeps the concept the brief asked for: the eye is the instrument, the star field is the window, and the visitor's hand is on the sampling clock. The first review found execution issues rather than a concept problem; the finish pass fixed the mobile control width, replaced the shrinking field raster with a live heat map and consistent SER colorbar, added the bathtub legend and target annotation, clarified the two SER readouts at the point of use, removed the unused DFE claim from the hero, and raised supporting type and control targets to readable and touchable sizes.

This pass adds the inverse question to the bench. The design explorer starts from the same channel and target, searches CTLE and FFE, and returns the pass region and its Pareto frontier. It is deliberately limited to two cost axes and a discrete grid; that keeps the result explainable and the frontier honest. The 56-cell table, the key and the solid/hatched map make the pass/fail fold readable without relying on color alone.

A second review of the design pass found real problems: the capped table hid most of the 56 rows, mid-tone cells fell below 4.5:1, narrow charts carried pass/fail in color alone, the static 1e-12 sentence and CSV disagreed with a changed target, and the 6,000-symbol grid overclaimed a 1e-12 pass. The finish pass removed the table cap and added disclosure labels; moved to a contrast-safe ramp with hatched misses and a key; generated the answer, summary, frontier and table from the current target; matched the lab's 24,000-symbol / 32-sample grid; and added the seed-stability and CTLE-noise caveats. The no-CTLE 1e-12 point is now scoped to this 30 dB channel and model, with the 24 dB counter-case stated next to it.

The open decisions remain: the interactive lab and design explorer are PAM4 only, the design search excludes DFE and transmitter FFE, the browser uses precomputed data rather than simulating the link, and the package is not on PyPI. The Python model now includes an optional symbol-spaced transmitter FFE, but the browser bench does not expose it.
