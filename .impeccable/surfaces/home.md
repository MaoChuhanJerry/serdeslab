# Home

## Scope

`docs/index.html` — the SerDesLab showcase and interactive eye lab. Static site; no backend.

## Mode

Experience, with an Operate section (the sampling-offset lab).

## Audience and job

A visitor arrives from the GitHub repository. They want to see what equalization does to a PAM4 eye and whether the project is real, then try one idea and find the code. A student should be able to explain the sampling-offset plot after using it for a minute.

## Proof

The lab plots are generated from the demo PAM4 link: 112 GBd, PRBS15, 24,000 symbols, 32 samples/UI, channel BW 0.35× baud, SNR 30 dB, 6 dB CTLE and a 7-tap least-squares FFE. Stage metrics, 1,000 folded traces per stage and 201-point bathtubs are stored in `docs/data/lab.json` and rebuilt from the Python package. The live field map is drawn from the 5 × 4 sweep in `docs/data/sweep_pam4.csv`; the raster plate is its fallback. The page does not invent results.

## Constraints

- Static HTML/CSS/JS on GitHub Pages; no third-party runtime requests.
- GalaxyJS supplies the cosmic motion; it is vendored with its MIT license.
- Motion respects `prefers-reduced-motion`; all controls work from the keyboard.
- No claims beyond the repository. The demo data is synthetic.
- The page works without JavaScript by showing the static figures and hiding the controls.

## Direction contract

**THESIS:** A signal bench at night. The eye diagram is the instrument and the star field is the window behind it; the visitor's hand supplies the sampling clock. This refuses both the dark SaaS hero and the page that simply frames a screenshot of an oscilloscope.

**OWN-WORLD:** Deep ultramarine field (`#071225`), bone text (`#ECE7DA`), one mint signal (`#7BF1DC`), amber for the uncompensated channel and violet for CTLE. Bricolage Grotesque carries the display voice, Familjen Grotesk the prose, Azeret Mono the measurements. Components are open plots, graticules, hairline rules and labeled controls, not cards. The sky, eye traces and bathtub are drawn live or from the Python dataset.

**STORY:** The visitor sees an open eye over a moving sky, moves the sampling clock away from center and watches the timing margin disappear. Switching the equalization stage explains the difference. The model section names what is real and what is simplified; the final block points back to the code that produced the figures.

**FIRST VIEWPORT:** 1440×900. A slim masthead with the wordmark and four text links sits over the star field. The hero uses a 12-column grid: copy on columns 1–5, the eye on 7–12, inset from the right edge so the 0.5 UI tick is not clipped. The wordmark is `clamp(3.7rem, 7.2vw, 6rem)` in Bricolage Grotesque, with one paragraph, two text actions and a signal/rate/pattern meta row. The eye diagram overlays raw and equalized traces over a dimmed GalaxyJS star field. No card, no badge row, no centered stack. At 960 and below the hero stacks and the plot follows the copy.

**FORM:** seed: none (unavailable; the Impeccable engine could not be installed in this session). Structure derived from the brief: an observatory plate as the first viewport, a direct-manipulation bench, a schematic, a measured field map, and a command block.

**FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

## Resolution

The finish pass is recorded in `DESIGN.md`: tokens, states, motion, accessibility, raster provenance and the remaining gaps. The browser check in `site-tests/` covers the loading, interaction, responsive, reduced-motion, error and no-JS paths, including the live field map and the mobile controls.

## Open decisions

- Whether the page also needs a separate NRZ lab. The first pass keeps the interactive lab on PAM4 and shows NRZ in the README.
- Whether to build browser-side simulation. The first pass uses precomputed data so the page stays fast and the artifacts remain reproducible.
- Whether the package will be published to PyPI.
