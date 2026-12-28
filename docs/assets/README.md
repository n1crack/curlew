# Curlew logo notes

## Concept
The head and neck of a curlew, seen from the side. The head is a full disc; the nape, the crown and
the top of the bill are one continuous curve that turns down at the tip. The bill is about as long
as the head is wide: long enough to say "curlew", short enough to fill a square icon.

Construction: a disc of radius 128 in a 512 box, a flat base, and a bill that is broad at the root
and ends in a small round tip.

## Files
- `mark.svg` – colour mark for light backgrounds (transparent)
- `mark-on-dark.svg` – same mark recoloured for dark backgrounds (extra)
- `mark-mono.svg` – single shape, `currentColor`
- `icon.svg` – 512 app icon, rounded tile (rx 116)
- `icon-small.svg` – 16–32 px version: larger bird, larger eye, broader bill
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
- Clear space: keep at least a quarter of the head's width free on all sides of the mark or lockup.
- Minimum sizes: `mark.svg` 24 px, wordmark 20 px x-height; below 32 px use `icon-small.svg`.
- Do not recolour the bill separately from the palette, rotate, outline, or add gradients/shadows.
- On mid-tone or photographic backgrounds use `mark-mono.svg`.
