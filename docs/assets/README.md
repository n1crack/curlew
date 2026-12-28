# Curlew logo notes

## Concept
A bold letter **C** is the bird's head; its upper terminal runs straight on into one long,
down-curved bill, and the C's counter is the open throat. The outline is a single sweep:
out along the bill, back around the curl — request out, response back — and "curl" is in the name.

Construction: ring R132 / r54 centred at (157, 246) in a 512 box, terminals cut radially,
bill top edge leaves the ring tangentially (no forehead corner), tapers 46 -> 24 with a round tip.

## Files
- `mark.svg` – colour mark for light backgrounds (transparent)
- `mark-on-dark.svg` – same mark recoloured for dark backgrounds (extra)
- `mark-mono.svg` – single shape, `currentColor`
- `icon.svg` – 512 app icon, rounded tile (rx 116)
- `icon-small.svg` – 16–32 px version: no eye, heavier and shorter bill, larger ring
- `wordmark-light.svg` / `wordmark-dark.svg` – mark + "curlew" (letters are drawn paths, no font)

## Palette
| Name | Hex | Use |
|---|---|---|
| Ink | `#13201D` | mark on light, icon tile, text on light |
| Bone | `#F1E7D3` | mark on dark, text on dark |
| Amber | `#E9A932` | bill / accent on dark (8.1:1 on Ink) |
| Deep Amber | `#C9820F` | bill on light backgrounds (graphic use only, 3.1:1 on white) |

Dark theme: background `#0F1917`, surface `#17231F`, raised surface `#1F2E2A`, border `#2C3D38`,
text `#EDE6D6`, muted text `#9BA8A1`, accent `#E9A932` (text on accent: `#13201D`).

Light theme: background `#FBF8F1`, surface `#FFFFFF`, sunken surface `#F1E7D3`, border `#E2D8C3`,
text `#13201D`, muted text `#5C6B66`, accent fill `#E9A932` (text on it `#13201D`),
accent for text/links `#955C05`.

## Usage
- Clear space: keep at least the ring's stroke width (the thickness of the C, about 30% of the
  ring's diameter) free on all sides of the mark or lockup.
- Minimum sizes: `mark.svg` 24 px, wordmark 20 px x-height; below 32 px use `icon-small.svg`.
- Do not recolour the bill separately from the palette, rotate, outline, or add gradients/shadows.
- On mid-tone or photographic backgrounds use `mark-mono.svg`.
