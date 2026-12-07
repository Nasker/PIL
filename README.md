# Rockin' Tech-Projects

![Rockin' Tech-Projects logo](Logo/exports/rtp-full-color-whitebg.png)

Visual identity for the **Rockin' Tech-Projects** label.

The logo is the `R'T-P` monogram, where:

- the apostrophe is a **guitar pick** (the *Rockin'*/music side);
- the hyphen is a **signal wave** — one sine cycle turning into one square-wave cycle (the *Tech* side);
- the letters are white with a heavy black outline.

## Files

### Editable

- `Logo/RTP-logo.vectorcraft` — source file (VectorCraft). `Logo/RTP-logo-draft*.vectorcraft` are the drafts from each iteration.

### Exports (`Logo/exports/`)

| Name | Contents | Use |
| --- | --- | --- |
| `rtp-full-*` | Mark + "Rockin' Tech-Projects" wordmark | banners, websites, print |
| `rtp-mark-*` | R'T-P monogram only | tight spaces, packaging, box art |
| `rtp-icon-*` | Pick + wave only | favicon, badge, PCB silkscreen |
| `*-color.*` | Color version, transparent background | general use |
| `*-whitebg.png` | Color on a white background | documents, cards |
| `*-mono.*` | All black, transparent background | silkscreen, engraving, single-color |
| `*-outline.*` | Black outlines only, interiors transparent (`.dxf` too for the mark) | engraving, PCB silkscreen, cutters |

Formats: PNG (RGBA, transparent background; `@2x`/`@3x`), SVG and PDF with text converted to outlines (no font dependencies).

## Conventions

- Letterforms: custom-drawn pointed serifs, no external font needed in the outputs — SVG/PDF are exported with text as outlines.
- Alignment guides in the source file: baseline `y=355.938`, roofline `y=82.836`, center axis `x=650`.
