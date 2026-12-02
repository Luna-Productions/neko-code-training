# Brand assets

| File | Use |
|------|-----|
| `logo.svg` | Primary mark. Scales cleanly, used in `README.md` and `SPECIFICATION.md`. |
| `logo.png` | 1250 × 1250 raster export of the same artwork, for contexts that do not render SVG (avatars, social previews, slides). |

## Embedding

From a document at the repository root:

```html
<p align="center">
  <img src="assets/logo.svg" alt="Neko Code" width="220">
</p>
```

Width is set per document (220 px on the README, 160 px in the specification). Keep the `alt` text.

## Artwork notes

The mark is line art on a near-black field: a violet gradient stroke (`#4c1d95` → `#c084fc`) over
`#050006`, so it reads correctly on both GitHub themes without a light/dark variant.

This SVG is a vector reconstruction of the supplied logo image, drawn to the same composition
(black cat, closed eyes, crescent pendant, whiskers, curled tail). The tail is drawn behind the body
so it reads as emerging from the silhouette, and the legs use one continuous two-lobed outline so the
paws stay legible at 120 px.

If you want the exact original file in place of the reconstruction, drop it in with the same
filenames and nothing else needs to change.

## Colours

| Token | Value |
|-------|-------|
| Field | `#050006` |
| Violet (deep) | `#4c1d95` |
| Violet (mid) | `#6d28d9` / `#9333ea` |
| Violet (light) | `#c084fc` |
| Collar gradient | `#7c3aed` → `#a855f7` → `#6d28d9` |
| Moon gradient | `#d8b4fe` → `#c084fc` → `#7c3aed` |
