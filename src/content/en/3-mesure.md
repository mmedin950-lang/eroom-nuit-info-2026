title: How we measure
nav: Measure
alt: The silicon wafer, whose rendering detail acts as a visual gauge of weight.
---
A **page's weight** is the sum of the bytes of every resource needed to display it: HTML, stylesheet, font, image. It is measured **without cache**, as for a first-time visitor.

## The rule, as we check it

For every pair of pages joined by a link, the destination weighs at most two thirds of the origin, or at most {{SEUIL}} KB. We check the heaviest page of each step against the lightest page of the previous step, in raw bytes, gzip and brotli.

## Results for this version of the site

{{RAPPORT}}

## Cache, back and reload

With the cache, the already downloaded font and stylesheet are not transferred again: real transfer is even lower. The Back button shows an already downloaded page without transferring anything. A reload loads the same page again: it is not a page change.

## Check it yourself

Open the developer tools, Network tab, tick "Disable cache", then browse. The total must drop by at least a third on every click, down to the threshold.
