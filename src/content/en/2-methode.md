title: The method, step by step
nav: Method
alt: The same silicon wafer, rendered with less detail at each step.
---
A page's weight does not depend on its address but on **how many pages you have already seen**. Each page exists in {{N}} versions, one per step. Links on a step 2 page always lead to step 3. No cookie, no server, no tracking: the step is written in the address.

## What goes, in order

1. **The designed typeface.** System fonts are already installed.
2. **Image resolution.** The image is re-encoded at the best quality that still respects the rule.
3. **Colour.** The image becomes a two-tone dither, like old newspapers.
4. **The external stylesheet** and **the image itself.** A few inline rules are enough, and the image description replaces it.

The meter stays until the end: it is the information the challenge asks for.

## Degrade as little as possible

For each step, the generator looks for the best possible image under one constraint: as long as the page is above the {{SEUIL}} KB threshold, the heaviest page of the step must weigh at most {{MARGE}} % of the lightest page of the previous step; under the threshold, the official rule is already met. This margin below two thirds is checked on raw weight and after compression (gzip, brotli).

The generator never fills a budget. It reduces until the rule holds, then stops. The rule therefore holds for **every possible path**, not just a demo path.

## What it costs the visitor

Nothing on the first click, a plainer style afterwards. Reading stays comfortable to the end: sufficient contrast, structured headings, alternative text.
