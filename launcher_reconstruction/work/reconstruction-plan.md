# Reconstruction Plan: Launcher UI (1371x867)

- **Reference**: `uploaded_media_1796641558127.jpg`
- **Canvas**: `1371 x 867` (`#111216` / `#121418` base, bottom footer `#111216`)
- **Positioning**: `position: absolute` inside `#canvas` (`1371x867`), centered on viewport when opened in browser.

## Component Mapping
1. **Top Hero Backdrop** (`0, 0, 1371, 290`): Atmospheric dark-teal Minecraft forest background with bottom fade gradient into `#121317`.
2. **Top-Left Friends Button** (`30, 22, 56, 56`): Rounded `8px`, `rgba(12,16,17,0.72)`, `1px solid rgba(255,255,255,0.12)`, SVG friends icon.
3. **Top-Left User Pill** (`100, 22, 188, 56`): Rounded `8px`, `rgba(12,16,17,0.72)`, `1px solid rgba(255,255,255,0.12)`, `user_avatar.png` (`30x30`) + `"skibbidigooner"`.
4. **Top Navigation** (`y=39`): `"HOME"` (`x=432`, `#FFFFFF`, bold), `"SERVERS"` (`x=528`, `#C8CCD0`), CB Red Logo (`650, 16, 71x67`), `"SETTINGS"` (`x=750`, `#C8CCD0`), `"ABOUT"` (`x=878`, `#C8CCD0`).
5. **Window Controls**: Minimize (`1220, 22, 56, 56`) and Close (`1290, 21, 57, 57`), rounded `8px`, `1px solid rgba(255,255,255,0.12)`.
6. **CONNECTING Button** (`437, 117, 498, 107`): Glassmorphic gradient fill, `2px solid rgba(255,255,255,0.35)`, `border-radius: 10px`, dotted spinner + `"CONNECTING"` (`26px`, bold, `#FFFFFF`) + chevron-down SVG.
7. **Launch Status Bar** (`26, 293, 960, 75`): `#181A1E`, `1px solid #2A2C32`, `border-radius: 8px`, cube SVG (`x=47`), `"Launch game to view details."` (`x=73`), gear SVG (`x=932`).
8. **News Card** (`26, 381, 960, 369`): `border-radius: 8px`, `1px solid #2A2C32`, scenic twilight Minecraft castle background + dark left/bottom gradient overlay, `"Launcher v2026.10"` (`x=57, y=412`), `"23 OCT 2026"` (`x=856, y=399`), 3 body lines, `author_avatar.png` (`57, 679, 28x28`) + `"Posted by ShonP40"`.
9. **Online Friends Panel** (`998, 293, 347, 457`): `#181A1E`, `1px solid #2A2C32`, `border-radius: 8px`, friends SVG + `"Online Friends"`, sad-face SVG + `"Nobody is currently online."`.
10. **Footer Bar** (`0, 814, 1371, 53`): `#111216`, `border-top: 1px solid #1E2025`, `cb_footer_logo.png` + `"2026.11.0"`, right `"Not affiliated with Mojang Studios or CheatBreaker, LLC."`.
