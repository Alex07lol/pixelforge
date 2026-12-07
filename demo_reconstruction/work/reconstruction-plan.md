# Reconstruction Plan: AdminLTE Login v2 (800x600)

- **Reference URL**: `https://adminlte.io/themes/v3/pages/examples/login-v2.html`
- **Canvas**: `800 x 600` (`#E9ECEF`)
- **Positioning**: Exact `position: absolute` coordinates inside `#canvas` (`800x600`) to prevent flex/grid rounding drift.

## Component Mapping
1. `reg_0001` (Card): `left: 220px; top: 67px; width: 360px; height: 466px`, `#FFFFFF`, `border-top: 3px solid #007BFF`, `border-radius: 4px`, subtle `box-shadow: 0 0 1px rgba(0,0,0,.125), 0 1px 3px rgba(0,0,0,.2)`.
2. `text_001` (`AdminLTE`): `top: 86px`, centered, `36px`, `"Admin"` (weight 700) + `"LTE"` (weight 300), `#212529`.
3. `reg_0016` (Header divider): `left: 220px; top: 142px; width: 360px; height: 1px`, `#DFDFDF`.
4. `text_002` (Subtitle): `top: 164px`, centered, `16px`, `#6C757D`.
5. Email input (`y=207, h=38`) + `reg_0106` envelope asset (`assets/reg_0106.png`).
6. Password input (`y=261, h=38`) + `reg_0107` lock asset (`assets/reg_0107.png`).
7. Remember Me checkbox (`reg_0052`, `240, 321, 22x22`) + `text_005` (`270, 324`, weight 700).
8. Sign In button (`reg_0044`, `463, 315, 97x38`, `#007BFF`).
9. Facebook button (`reg_0055`, `240, 361, 320x38`, `#007BFF`).
10. Google+ button (`reg_0071`, `240, 407, 320x38`, `#DC3545`).
11. Footer links (`text_010` at `y=463`, `text_011` at `y=493`, `#007BFF`).
