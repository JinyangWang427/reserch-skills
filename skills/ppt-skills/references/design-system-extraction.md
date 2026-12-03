# Design System Extraction

Use this guide when a user supplies a PowerPoint template, a reference deck, screenshots, or brand guidelines.

## 1. Inspect representative pages

Do not infer the whole design from the cover alone. Inspect at least:
- Cover
- Standard content page
- Dense text page
- Diagram or chart page
- Closing page

Record which elements are fixed by the master and which are page-specific.

## 2. Extract design tokens

Create a compact design specification before authoring:

| Token | What to record |
| --- | --- |
| Canvas | Aspect ratio, page width and height |
| Background | Main background, alternate section backgrounds |
| Color | Primary, accent, secondary, neutral, semantic colors |
| Typography | Font families, title/body/caption sizes, weights |
| Spacing | Outer margins, column gaps, vertical rhythm |
| Grid | Number of columns, alignment anchors, content width |
| Components | Title bars, cards, dividers, page numbers, labels |
| Graphics | Line width, corner radius, icon style, chart treatment |

When exact color/font extraction is not possible, approximate conservatively and label the values as approximations rather than claiming exact brand tokens.

## 3. Preserve the template's visual grammar

- Keep recurring title placement, page numbering, margins and alignment.
- Reuse existing master layouts and components where practical.
- Match the visual weight of the template: a restrained academic template should not suddenly become a glossy marketing deck.
- Use the same semantic color for the same concept across pages.
- Add new components only when they fit the existing visual language.

## 4. Build a small component library

Typical reusable components:
- Page title and subtitle
- Section label
- Key metric
- Evidence card
- Process step
- Architecture module
- Quote or takeaway
- Footnote/source line

Each component should define its padding, text hierarchy, border/fill, and alignment.

## 5. Check contrast and projection readability

- Text/background contrast must remain strong.
- Do not rely on color alone to distinguish categories.
- Small captions and dense labels should remain readable at presentation size.
- Test the deck at normal slide scale, not only zoomed in on a desktop.
- If a chart or diagram needs a long explanation, simplify it or split it across slides.

## 6. When there is no reference template

Choose one visual direction and document it before building. Keep the palette compact, use no more than a few type sizes, and establish consistent spacing. Avoid mixing unrelated styles or using decorative effects as a substitute for hierarchy.
