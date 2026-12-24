# Neo Attendee design system

Same system as Meeting Plus Server (`design-system/meeting-plus/MASTER.md` in that repo), made with the
[ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) skill. When a token changes in one product,
change it in the other. `static/css/app.css` is the source of truth for the values.

| Role | Value |
|------|-------|
| Pattern / style | App shell (sidebar, table, side panel) / Minimalism & Swiss |
| Dials | Variance 3, motion 2, density 7 |
| Accent, focus ring | `#2563EB` (hover `#1D4ED8`), white text |
| Background / card | `#F8FAFC` / `#FFFFFF` |
| Foreground / muted text | `#1E293B` / `#475569` |
| Border | `#E2E8F0`, strong `#CBD5E1` |
| Success, warning, danger, info | `#15803D` on `#F0FDF4`, `#A16207` on `#FEFCE8`, `#B91C1C` on `#FEF2F2`, `#1D4ED8` on `#EFF6FF` |
| Font | Be Vietnam Pro 400/500/600/700, self-hosted |
| Spacing / radius | 4, 8, 16, 24, 32, 48 px / 6, 8, 12 px |
| Icons | Lucide, drawn by `static/css/icons.css` |

## Using it with Bootstrap

- Bootstrap 5.3 is the base layer. `app.css` maps the tokens to its variables, so `btn btn-primary`, `card`, `table`,
  `badge bg-success`, `alert alert-info`, `form-control` already have the right look. Do not write hex colours in templates.
- Page: `<div class="page">` with a `<div class="page-head">` holding the `h1` and its actions.
- List tables: `table table-stack` with `data-label` on each `td`; rows become blocks on phones.
- Facts: `<dl class="facts">` in a card. Nothing to show: `<div class="empty">` with an icon, a sentence and an action.
- Icons: `<i class="bi bi-name"></i>`, always next to text or on a control with an `aria-label`. To add one, add a line to `icons.css`; a test fails if it is missing.

## Rules

- Text contrast 4.5:1, visible focus, labels on every field, status in words and not only in colour.
- Controls 40 px high, 36 px in dense toolbars and tables. Transitions 180 ms, none under `prefers-reduced-motion`.
- No CDN, no emoji as icons, no gradients.
