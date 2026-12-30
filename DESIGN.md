# Design notes

The site is a signal bench at night. The eye diagram is the instrument, the star field is the window behind it, and the visitor's hand supplies the sampling clock. That image drives the visual and interaction decisions below.

The page lives in `docs/` and is meant for GitHub Pages. Every number it shows comes from the Python package, either through `docs/data/lab.json` or the sweep CSV. This file records the tokens, motion, accessibility work, and where each shipped raster came from.

## Direction

The page had to avoid two common shapes: a dark SaaS hero with a gradient and a row of badges, and a page that simply frames a screenshot of an oscilloscope. It also had to avoid the usual AI-page habits: decorative cards, glass panels, glowing borders, all-caps eyebrows above every heading, numbered sections with no meaning, and stock phrases in the copy.

The replacement is an observatory plate that turns into a working bench. The first viewport pairs a large, tightly tracked wordmark with an eye diagram drawn over the GalaxyJS star field. The next section puts the visitor in control of the sampling offset and the equalization stage. The rest of the page explains the signal path, shows where the link runs out of margin, and points back to the command that produced the data.

What is on the page is the result of a choice. There are no cards, no rounded panels, no gradient text, no glass blur, no icon set, and no stock imagery. Rules are hairlines. Corners are square. Color is reserved for the three signal stages and the live SER readout. The type does the structural work.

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
| Run | Point back to the code | Install commands with a copy button, repository and README links |
| Footer | Credit the assets | Author links, GalaxyJS, typefaces, license details, no tracking |

The lab is the only Operate section. It starts on the equalized stage at offset 0, so the first state shows the open eye and the lowest SER. Changing the stage updates the eye, the bathtub emphasis, the live SER, the measured SER, eye height and eye width together. Moving the offset updates the eye cursor, the bathtub marker, the live SER and the slider's `aria-valuetext`.

## Motion

Motion is there to make the data feel live, not to fill space.

- GalaxyJS renders a starfield in a WebGL2 canvas behind the hero. The site uses `speed: 0.16`, `exposure: 0.52`, `twinkle: 0.9` and `interactive: false`. CSS dims it (`saturate(.62) brightness(.7)`) and masks the bottom edge into the page field. The library checks `prefers-reduced-motion` and stops its animation.
- On first load, the hero draws the graticule and labels first, then reveals the raw and equalized traces from left to right over 1.5 seconds with a cubic ease-out. The cursor is drawn at the end. The reveal runs once and is skipped under reduced motion.
- Hover and focus transitions are 180ms. Smooth scrolling is enabled for anchor links.
- `prefers-reduced-motion` disables the trace reveal and the CSS transitions and turns off smooth scrolling.

The lab itself does not animate. Dragging the slider redraws the cursor and bathtub marker directly; the stage switch redraws a pre-rendered trace layer.

## States

- Initial loading: controls are present but disabled; the lab status says "Loading the eye data…"; the canvases are empty over the plot background. The hero canvas is transparent over the star field.
- Ready: controls enable, labels take the stage colors, the live SER appears, and the status names the symbol and trace counts.
- Data error: the page adds an error state to all chart shells, shows the Python-generated fallback figures, prints a message naming `data/lab.json` and the local-server command, and leaves the controls disabled. The status element has `role="status"`.
- No JavaScript: the `no-js` class hides the canvases and controls and shows the static figures. The inline head script removes `no-js` and adds `js` before first paint.
- Copy: the button writes the three commands to the clipboard and shows "Copied" in a status element; a fallback path uses `execCommand` when the async clipboard is unavailable.
- Focus: links and buttons use `:focus-visible`; the radio labels show a ring through `:has(input:focus-visible)`; the range thumb has its own focus ring.

## Responsive behavior

- At 1440 the hero is a 12-column composition: copy on columns 1–5, eye on 7–12. The chart is inset from the page edge so the 0.5 UI tick is not clipped.
- Between 960 and 1120 the hero remains two-column and the lab moves under a full-width control block. At 960 and below the hero stacks and the plot follows the copy.
- At 768 the lab controls use two columns and the eye and bathtub sit side by side. The tables and terminal use their own scroll or wrap behavior rather than widening the page.
- At 390 the hero, lab, model, field and run sections are single-column. The model chain becomes a vertical list at 440 and below. The terminal wraps its commands at 700 and below.
- Charts redraw on content-box changes through `ResizeObserver`; there is no horizontal page overflow at 1024, 768 or 390.

## Accessibility

- Semantic landmarks: `header`, `main`, sections with accessible names, `footer`. The skip link jumps to `#lab`.
- The stage selector is a fieldset with a legend and native radio inputs. The offset control is a range input with a visible label, an output, a scale, and a hidden description; its `aria-valuetext` includes the current SER. The live SER output is labeled by its caption.
- Canvases are `role="img"` with labels that update when the stage or offset changes. Fallback images have descriptive alt text.
- Status and copy feedback use `role="status"` / `aria-live="polite"`.
- Text contrast is 5.9:1 or better against the field. Controls and focus rings use the palette's brighter colors. The selected stage is marked by the radio state, the label color and the dot, not color alone.
- Motion follows `prefers-reduced-motion`. The no-JS path remains readable and shows the static plots.
- Supporting text uses a 12px floor and canvas ticks use 11px. Stage rows, the slider, the center button, the terminal copy button and the main links have 44px touch areas; the inline nav and hero links use an expanded hit area that leaves the typography unchanged. The live field map omits cell numbers when they would be too small to read and keeps the axes, colorbar labels and CSV link.
- The field canvas has a descriptive label; its values are available in the disclosure table and the linked CSV. The cell readout is visual, and the table covers keyboard and screen-reader access.

## Copy

Reader-facing page and README text was edited against the Humanizer patterns: plain claims, few dashes, no staged openers, no one-line verdicts, no forced triads, no decorative bold labels, no stock words such as "robust", "seamless" or "showcase". The site uses the same voice as the README. Technical terms are kept where they help the reader, and assumptions are stated next to the numbers they affect.

## Data pipeline

- `serdeslab demo` produces the five README PNGs. The committed PNGs match a fresh run byte for byte.
- `python scripts/build_site_assets.py` builds `docs/data/lab.json`, `docs/data/sweep_pam4.csv`, `docs/images/sweep_pam4.png`, `docs/images/sweep_pam4_plate.png` and the four site WebPs. It uses the package's own `build_lab_dataset`, `sweep_link`, and `plot_sweep`.
- The live field map draws from `docs/data/sweep_pam4.csv` on a canvas. It shows raw SER values in the cells and on the colorbar, with a log color mapping. Cell annotations are omitted when the cells are too narrow; the axes, colorbar and CSV link remain. A pointer or tap highlights the cell and updates a one-line readout, and a disclosure table lists all 20 values for keyboard and screen-reader access. The static WebP plate is the fallback for a failed request or disabled JavaScript.
- The lab dataset is the demo PAM4 link: 112 GBd, PRBS15, 24,000 symbols, 32 samples/UI, channel bandwidth 0.35× baud, 30 dB SNR, CTLE 6 dB and a 7-tap FFE, seed 7. Each stage has 1,000 folded traces with 65 UI points, and the bathtub has 201 offsets from −0.5 to +0.5 UI. The target SER is `1e-12`.
- The sweep uses channel bandwidth 0.20–0.40× baud and SNR 20–32 dB, 6,000 symbols, 16 samples/UI, 61 bathtub offsets and target `1e-12`; CTLE 6 dB and 7-tap FFE stay fixed. The site plate uses the untitled branch of `plot_sweep`.

## Raster provenance

| File | Source |
|---|---|
| `eye_pam4_compare.png`, `eye_pam4_stages.png`, `bathtub_pam4.png`, `eye_nrz_compare.png`, `bathtub_nrz.png` | `serdeslab demo` with defaults (24,000 symbols, 32 samples/UI, seed 7, target 1e-12, 201 offsets, 160 dpi). Fresh output matched the committed files. |
| `eye_pam4_compare.webp`, `eye_pam4_stages.webp`, `bathtub_pam4.webp` | WebP conversions of the PNGs above, max 1600px wide, quality 82, written by `scripts/build_site_assets.py`. |
| `sweep_pam4.png` | Titled sweep plate from `scripts/build_site_assets.py` at the grid above. |
| `sweep_pam4_plate.png`, `sweep_pam4_plate.webp` | Untitled version of the same sweep. The WebP is the fallback for the live field map, and the PNG is its source. |
| `site-card.png` | A 1200×630, device-pixel-ratio 1 screenshot of the built page captured with Playwright and Chrome. No overlays or retouching. |
| `docs/data/lab.json` | `scripts/build_site_assets.py` via `build_lab_dataset`. |
| `docs/data/sweep_pam4.csv` | `scripts/build_site_assets.py` via `sweep_link`. |

## Assets and licenses

- GalaxyJS 4.0.0, MIT, pinned at commit `55c33efb1d4992a23a47aa6346c9fbe0125dff18`. The vendored bundle, license and source note are in `docs/vendor/galaxy/`. The page uses the WebGL2 starfield scene; the optional three.js scenes in the library load three from a CDN, and the page does not open that path. The browser check confirms that no third-party requests are made.
- Bricolage Grotesque, Familjen Grotesk and Azeret Mono, SIL OFL 1.1. Font files and license texts are in `docs/fonts/`.
- All charts, the star field, the canvas drawing, the favicon and the page layout are generated or written for this project. No stock photography or AI-generated imagery is used.
- Playwright and `playwright-core` are used for verification only.

## Process and verification

The design work followed the [Impeccable](https://github.com/pbakaus/impeccable) new-work and craft-floor guidance. The Impeccable context/seed step could not run because its engine was not installed in this environment, so the direction contract was written directly and the build was verified with a browser. The README was edited with the [Humanizer](https://github.com/blader/humanizer) patterns.

- Python: 67 tests pass on Python 3.10. The suite covers the model, sweeps, lab data, CLI, site assets and the data in `docs/`.
- Browser: 78 checks pass in Chrome via Playwright against a local server. The checks cover data loading, stage and offset changes, canvas redraws, the live field map and its readout/table, the copy button, accessible names and labels, the absence of third-party requests, layout and control targets at 1024 / 768 / 390, reduced motion, a failed lab request, a failed sweep request and the no-JS path.
- Screenshots were reviewed at 1440×900, 1024×900, 768×900 and 390×844. The page has no horizontal overflow at those widths, and chart heights stay bounded at the narrow breakpoints.
- The README numbers match the demo run and the committed site data.
- Known gap: no continuous integration workflow is committed yet. The commands in the README are the checks run locally.

## Verdict

The page keeps the concept the brief asked for: the eye is the instrument, the star field is the window, and the visitor's hand is on the sampling clock. A separate review of the built screenshots and source found execution issues rather than a concept problem. The finish pass fixed the mobile control width, replaced the shrinking field raster with a live heat map and consistent SER colorbar, added the bathtub legend and target annotation, clarified the two SER readouts at the point of use, removed the unused DFE claim from the hero, and raised supporting type and control targets to readable and touchable sizes.

The open decisions from the brief remain open: the interactive lab is PAM4 only, the browser uses precomputed data rather than simulating the link, the package is not on PyPI, and there is no transmitter FFE model.
