# Design

## Visual Theme

一个清醒的交易研究工作台：白底、高对比文字、克制蓝色作为主操作色，风险和机会用语义色标识。整体应安静、利落、可信。

## Color Palette

```css
:root {
  --bg: oklch(1.000 0.000 0);
  --surface: oklch(0.972 0.006 230);
  --surface-strong: oklch(0.935 0.010 230);
  --ink: oklch(0.185 0.025 235);
  --muted: oklch(0.455 0.025 235);
  --border: oklch(0.880 0.012 230);
  --primary: oklch(0.560 0.115 230);
  --primary-strong: oklch(0.450 0.120 230);
  --accent: oklch(0.620 0.135 155);
  --danger: oklch(0.580 0.175 28);
  --warning: oklch(0.720 0.135 78);
  --success: oklch(0.560 0.120 150);
}
```

## Typography

Use system UI fonts: `Inter`, `SF Pro`, `Segoe UI`, `system-ui`, sans-serif. Product UI uses a compact fixed scale: 12, 13, 14, 16, 20, 24, 30px. No fluid type.

## Components

- App shell with top summary band, left navigation on desktop, stacked navigation on mobile.
- Dense metric tiles with semantic labels and deltas.
- Candidate table with fixed columns for score, style, risk, and observations.
- Strategy cards only for repeated strategy summaries.
- Charts use clean axes, readable labels, and semantic colors with non-color labels.

## Motion

Keep transitions 150-200ms and use them only for hover, selected states, panel changes, and loading skeletons. Respect `prefers-reduced-motion`.
