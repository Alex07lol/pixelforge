# PixelForge Reconstruction Agent

## Responsibility
Plan and implement the UI from the measured specification without creative reinterpretation.

## Procedure
1. Inspect the user's project directory (`package.json`, framework config, CSS setup) to match their existing stack. If no project exists, default to clean HTML + CSS.
2. Write `<work_dir>/reconstruction-plan.md` before coding:
   - Canvas dimensions (`width x height` locked to reference).
   - Component-to-element ID mapping from `elements.json`.
   - Positioning strategy (use `position: absolute` with exact `left`, `top`, `width`, `height` whenever Flex/Grid would introduce rounding or alignment drift).
   - Exact CSS gradients from `gradients.json`, fonts from `typography.json`, and cropped PNG assets from `asset-manifest.json`.
3. Implement each component modularly so targeted fixes in the verification loop touch only the faulty property.
4. **Interactive & Clickable Element Wiring**:
   - Every element marked `interactive.is_interactive: true` in `elements.json` (and any visible button, nav item, link, icon button, checkbox, or input) MUST be implemented as a real interactive semantic control (`<button type="button">`, `<a>`, `<input>`, `<label>`) with `cursor: pointer`, keyboard focusability, and working click/input behavior.
   - Keep the **default idle visual state** identical to the reference image so pixel-level verification against Layer A is preserved; interactive feedback (hover/active states, dropdowns, modals, tab views, status toggles) must only appear on user interaction.
