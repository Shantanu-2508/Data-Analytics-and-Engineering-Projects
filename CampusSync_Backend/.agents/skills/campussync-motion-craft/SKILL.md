---
name: campussync-motion-craft
description: Apply accessible, purposeful motion and visual polish to the CampusSync web app while keeping its existing warm visual identity and lightweight HTML/CSS/JavaScript stack.
---

# CampusSync motion craft

Use this skill for motion, visual finesse, transitions, interaction feedback, or animation performance work in this repository.

## Read first

- Read `app-shell.css`, `CampusSync_.html`, and `app-shell.js` before changing shared UI.
- Use the installed `ui-ux-pro-max` skill for design-system and accessibility guidance. Query its local search tool for targeted UX outcomes; preserve CampusSync's warm green, sage, gold, and terracotta tokens.
- Use `motionmaxxing` for its ideas about brand-specific motion, continuity, emphasis, and reading time. It targets films; do not bring its film renderer, 3D runtime, copied film layouts, or new animation dependencies into the app.

## Motion rules

1. Give each movement a job: reveal a new route, show a selected state, confirm an action, or direct attention to the next step.
2. Keep navigation and control feedback brisk (about 140–240 ms). Use a slightly longer entrance for route or dialog changes (about 300–450 ms). Do not use one duration for every interaction.
3. Prefer `transform` and `opacity`. Do not animate width, height, margins, padding, or other layout properties. Avoid `transition: all`, perpetual loops, animated large shadows, and decorative motion that competes with reading.
4. Use at most one prominent moving element at a time. Stagger only short lists, keep delays small, and let content settle quickly.
5. Keep interaction state correct without `animationend` or `transitionend`. Rapid changes must immediately show the latest selected state.
6. Respect `prefers-reduced-motion`: remove decorative entrance motion, stop smooth scrolling, and leave clear final states. Never make information available only through animation.
7. Preserve keyboard focus, visible focus indicators, semantic controls, existing breakpoints, light and dark themes, and all behavior.
8. Do not add a library for simple transitions. Keep the app's existing tokens and provide an explicit reason before introducing new visual foundations.

## Finish

- Review changed selectors against both themes and mobile breakpoints.
- Inspect reduced-motion overrides and confirm no state depends on timing callbacks.
- Summarize the user-facing effect and the exact files changed. Do not claim browser or device profiling unless it was performed.

## Adapted sources

- `ui-ux-pro-max`: local sibling skill, especially animation, reduced-motion, and touch-interaction rules.
- `motionmaxxing`: local sibling skill, adapted for interaction motion rather than film beats.
