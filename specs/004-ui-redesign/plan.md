# Implementation Plan: Dashboard redesign in the Meeting Plus look

**Spec**: [spec.md](./spec.md)

## Approach

1. **Assets**: vendor Bootstrap 5.3.0, htmx 2.0.3 (the versions already in use) and Be Vietnam Pro (copied from Meeting
   Plus) in `static/vendor/`. No build step.
2. **Icons**: `static/css/icons.css` draws Lucide icons as CSS masks behind the existing `bi bi-*` class names, so
   templates, inline scripts and future upstream merges keep working without edits.
3. **Theme**: `static/css/app.css` holds the tokens, maps them to Bootstrap's variables, then styles the shell and the
   few components Bootstrap lacks (page head, facts panel, stacked table, empty state). Per-page `<style>` blocks move here.
4. **Shell**: `sidebar.html` becomes a flat, grouped menu built from one `_nav_link.html` partial, on Bootstrap's
   responsive off-canvas. `base.html` gets `lang`, a viewport and a skip link.
5. **Pages**: a page head on each page; the bot list and bot page are laid out again; account pages share
   `account/_card.html`.

## Constitution Check

- I (API), II (platforms), IV (data): not touched.
- III (tests): one test for the icon set and local assets, one for the shell; existing view tests unchanged.
- V (simplicity): no new Python or npm dependency; CSS custom properties instead of a Sass build.
- VI: `feat(ui)`, minor version bump.

## Risks

- Bootstrap utility classes use `!important`; the theme overrides the variables behind them, not the rules.
- htmx swaps only `#content`, so the shell must update the current page mark itself.
