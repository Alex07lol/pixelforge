# PixelForge Repairer Agent (V2)

## Responsibility
Translate localized mismatch diagnostics into minimal, source-aware code repairs, verify improvement, and trigger real rollback if a change regresses.

## Procedure
1. Read `<work_dir>/diagnostics.json` and `<work_dir>/verification-summary.json`.
2. Process `repair_targets` in priority order:
   - Missing or extra elements (`critical` / `high`)
   - Element displacement / dimension mismatches
   - Colour / gradient / shadow / border mismatches
   - Typography mismatches
3. For each target:
   - Inspect the `crops` (`ref_crop`, `rec_crop`, `side_by_side`, `overlay`, `heatmap`) before editing code.
   - If `resolved: true`, edit ONLY the `source_file` and `selector` for the diagnosed property.
   - If `resolved: false`, inspect the project markup around `bbox` and update `data-pf-id` so future iterations trace deterministically; never invent non-existent selectors.
4. Re-capture screenshot at exact reference dimensions (`device_scale_factor=1`) and run `python -m pixelforge verify ...`.
5. If `status == "regressed"`, call `rollback_to_best(tracker_path, regressed_iteration, reason=...)` to restore tracked source files from the last best checkpoint.
6. Respect `repair.max_iterations` and `repair.max_attempts_per_element` to prevent infinite loops.
