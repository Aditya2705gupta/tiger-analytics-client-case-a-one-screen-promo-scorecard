# Prototype design notes

## Design system

Restyled on 24 Dec 2026 to the Hub design master (`templates/design`, the same master as the redBus project). It is
built on the core tokens of Astryx, Meta's design system. The earlier design is in git history.

- **Theme:** light by default; dark stays behind the theme switch and is remembered.
- **Stage band:** one dark band at the top, the only dark surface in light mode: the headline, the main number and
  the flowchart in a white card.
- **Type:** Outfit (the closest free font to Articulat), the font on Tiger Analytics's website. Sizes 12 to 42 px, sentence-case labels.
- **Colour:** page `#f1f4f7`, white surfaces, text `#0a1317` and `#445564`. One accent, Tiger Analytics's colour
  (`#0b5fd6`). Status colours are Astryx's.
- **Depth:** by stacking. Flat cards get a border, raised content the low or medium shadow, the phone a device shadow.
- **Radius and controls:** radii 8, 12 and 16 px; buttons 36 px tall.
- **Phone:** always light, in Tiger Analytics's own app look, unchanged.
- **Layout:** nothing overlaps; no disclaimer footer.

