# Home

## Scope

`docs/index.html` — the SerDesLab showcase, interactive eye lab, live field map and design explorer. Static site; no backend.

## Mode

Experience, with Operate sections (the sampling-offset lab and the inverse design explorer).

## Audience and job

A visitor arrives from the GitHub repository. They want to see what equalization does to a PAM4 eye and whether the project is real, then ask what equalization is enough for a target and find the code. A student should be able to explain the sampling-offset plot after using it for a minute, and an engineer should be able to read the design frontier without mistaking it for a sign-off tool.

## Proof

The lab plots are generated from the demo PAM4 link: 112 GBd, PRBS15, 24,000 symbols, 32 samples/UI, channel BW 0.35× baud, SNR 30 dB, 6 dB CTLE and a 7-tap least-squares FFE. Stage metrics, 1,000 folded traces per stage and 201-point bathtubs are stored in `docs/data/lab.json` and rebuilt from the Python package. The live field map is drawn from the 5 × 4 sweep in `docs/data/sweep_pam4.csv`; the raster plate is its fallback. The design map is drawn from the 56-candidate grid in `docs/data/design.json`: CTLE 0–12 dB in 2 dB steps × FFE 0–7 taps at the demo channel, 24,000 symbols, 32 samples/UI, 12,000 held out, seed 7 and no DFE. A candidate passes when both measured and Gaussian-fit SER are at or below the selected target; the frontier is the nondominated passing set over CTLE peaking and FFE length. The five targets are 1e-3, 1e-4, 1e-6, 1e-9 and 1e-12. At 1e-12 the frontier is one point, a 5-tap FFE with no CTLE; at 1e-4 it is CTLE 4 dB or a 3-tap FFE; at 1e-3 a 2 dB CTLE + 2-tap FFE joins them. Across seeds 7–10 the frontier was stable at all five targets and the 1e-3 pass count moved between 47 and 49. The page does not invent results, and it states that a 1e-12 pass is a Gaussian-fit decision at this symbol length.

## Constraints

- Static HTML/CSS/JS on GitHub Pages; no third-party runtime requests.
- GalaxyJS supplies the cosmic motion; it is vendored with its MIT license.
- Motion respects `prefers-reduced-motion`; all controls work from the keyboard.
- No claims beyond the repository. The demo data is synthetic, and the design search is a scouting grid rather than an optimizer. Its no-CTLE 1e-12 point is scoped to this 24,000-symbol, 30 dB channel and CTLE model; the 24 dB counter-case is stated.
- The browser lab keeps the transmitter unshaped; the Python CLI and API add a symbol-spaced transmitter FFE. The design search still covers CTLE peaking and FFE length only.
- The page works without JavaScript by showing the static figures (including the desktop or mobile 1e-12 design pass map and its key), hiding the controls and exposing the CSVs.

## Direction contract

**THESIS:** A signal bench at night. The eye diagram is the instrument and the star field is the window behind it; the visitor's hand supplies the sampling clock. This refuses both the dark SaaS hero and the page that simply frames a screenshot of an oscilloscope.

**OWN-WORLD:** Deep ultramarine field (`#071225`), bone text (`#ECE7DA`), one mint signal (`#7BF1DC`), amber for the uncompensated channel and violet for CTLE. Bricolage Grotesque carries the display voice, Familjen Grotesk the prose, Azeret Mono the measurements. Components are open plots, graticules, hairline rules and labeled controls, not cards. The sky, eye traces and bathtub are drawn live or from the Python dataset.

**STORY:** The visitor sees an open eye over a moving sky, moves the sampling clock away from center and watches the timing margin disappear. Switching the equalization stage explains the difference. The field map shows where the channel and noise stop working; the design panel runs the question backward and returns the smallest equalizer in a CTLE/FFE grid, with the nondominated tradeoffs. The model section names what is real and what is simplified; the final block points back to the code that produced the figures.

**FIRST VIEWPORT:** 1440×900. A slim masthead with the wordmark and five text links sits over the star field. The hero uses a 12-column grid: copy on columns 1–5, the eye on 7–12, inset from the right edge so the 0.5 UI tick is not clipped. The wordmark is `clamp(3.7rem, 7.2vw, 6rem)` in Bricolage Grotesque, with one paragraph, two text actions and a signal/rate/pattern meta row. The eye diagram overlays raw and equalized traces over a dimmed GalaxyJS star field. No card, no badge row, no centered stack. At 960 and below the hero stacks and the plot follows the copy.

**FORM:** Structure derived from the brief: an observatory plate as the first viewport, a direct-manipulation bench, a schematic, a measured field map, an inverse pass map, and a command block. The Impeccable context and craft-floor were loaded for the design-search pass; the first pass wrote the direction directly because its engine was unavailable then.

**FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

## Resolution

The finish pass is recorded in `DESIGN.md`: tokens, states, motion, accessibility, raster provenance and the remaining gaps. The browser check in `site-tests/` covers the loading, interaction, responsive, reduced-motion, error and no-JS paths, including the live field map, the design pass map, the dynamic answer, the key, the frontier list, the 56-candidate table and the mobile controls.

## Open decisions

- Whether the page also needs a separate NRZ lab. The first pass keeps the interactive lab on PAM4 and shows NRZ in the README.
- Whether to build browser-side simulation. The page uses precomputed data so it stays fast and the artifacts remain reproducible.
- Whether the design search should add DFE and transmitter FFE, and whether a continuous tap optimizer belongs here. The current grid is limited to CTLE peaking and FFE length.
- Whether the package will be published to PyPI.
