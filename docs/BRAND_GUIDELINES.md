# StillSkilled brand guidelines

## Name and language

| Item | Official wording |
| --- | --- |
| Product name | StillSkilled |
| Full project title | StillSkilled – Intelligent Skill Retention and Competency Management Platform |
| Primary tagline | You learned it. Can you still do it? |
| Secondary tagline | Track. Assess. Retain. Improve. |

Write **StillSkilled** as one word with both S characters capitalized. Use `stillskilled` for safe lowercase metadata such as the private npm package name. Use the full title in formal documents and browser metadata, and the short name in navigation, account messages, and admin headings. Preserve established technical identifiers when referring to the installation.

## Product description

StillSkilled is an intelligent competency management platform designed to help individuals and organisations track professional skills, evaluate proficiency, identify potential skill deterioration and recommend timely practice to maintain competency.

Use that wording for long-term positioning. For current capabilities describe the skill catalogue, practice tracking, personal proficiency ratings, and self-reported evidence. Label sample quizzes, simulated analytics, and the organisation prototype as demos. The primary tagline asks a question about retention. The secondary tagline describes the product direction.

## Colour and typography

| Colour | Value | Use |
| --- | --- | --- |
| Lime | `#BEF279` | Icon tile, dark wordmark accent, and existing primary actions |
| Deep green | `#285933` | Light wordmark accent |
| Ink | `#19221D` | Light wordmark and light-mode text |
| Evergreen | `#171F1A` | Icon stroke and light-theme sidebar |
| Off-white | `#F0F4EE` | Dark wordmark lettering |
| Mist | `#F5F7F4` | Light workspace background |

Keep the existing Segoe UI, Aptos, system sans-serif typography and the existing semantic theme tokens. The wordmark uses a heavier weight and the two parts share a baseline.

## Logo use

- The primary lockup places the compact mark to the left of the SVG wordmark. The continuous S and opposing tips represent skills maintained through repeated practice.
- Use `src/assets/wordmark-light.svg` on light surfaces and `src/assets/wordmark-dark.svg` on dark surfaces, including the evergreen sidebar. The application chooses the matching variant automatically.
- Use `src/assets/mark.svg` alone for the favicon and collapsed sidebar. The solid tile and wide strokes are intended to read at small sizes.
- Preserve the original proportions and leave roughly a quarter of the icon width clear around a standalone lockup. Avoid rotating, stretching, adding gradients, or applying the logo to busy imagery.
- Provide the linked mark with the accessible name **StillSkilled home**. Give its companion images empty alternative text so screen readers announce the name once.

Brand copy lives in `src/config/brandCopy.ts`. React logo references are in `src/config/brand.ts`.
