---
name: GROUND//RCA
description: From noisy signals to an evidence-backed root cause.
colors:
  operational-teal: "oklch(0.68 0.12 200)"
  void: "oklch(0.11 0.008 200)"
  surface: "oklch(0.17 0.014 200)"
  surface-raised: "oklch(0.205 0.016 200)"
  elevated: "oklch(0.23 0.018 200)"
  surface-hover: "oklch(0.255 0.022 200)"
  instrument-white: "oklch(0.95 0.008 200)"
  telemetry: "oklch(0.76 0.02 200)"
  muted: "oklch(0.67 0.024 200)"
  faint: "oklch(0.50 0.025 200)"
  divider: "oklch(0.32 0.025 200 / 0.72)"
  divider-strong: "oklch(0.42 0.04 200 / 0.8)"
  operational-teal-dim: "oklch(0.32 0.075 200 / 0.58)"
  verified: "oklch(0.72 0.14 155)"
  verified-surface: "oklch(0.22 0.045 155 / 0.55)"
  review: "oklch(0.78 0.14 82)"
  review-surface: "oklch(0.25 0.045 82 / 0.5)"
  blocked: "oklch(0.65 0.18 25)"
  blocked-surface: "oklch(0.235 0.05 25 / 0.5)"
typography:
  headline:
    fontFamily: "IBM Plex Sans, system-ui, sans-serif"
    fontSize: "1.35rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  title:
    fontFamily: "IBM Plex Sans, system-ui, sans-serif"
    fontSize: "0.88rem"
    fontWeight: 500
    lineHeight: 1.35
  body:
    fontFamily: "IBM Plex Sans, system-ui, sans-serif"
    fontSize: "0.78rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "IBM Plex Sans, system-ui, sans-serif"
    fontSize: "0.68rem"
    fontWeight: 500
    lineHeight: 1.4
  machine:
    fontFamily: "IBM Plex Mono, ui-monospace, monospace"
    fontSize: "0.72rem"
    fontWeight: 400
    lineHeight: 1.4
rounded:
  xs: "3px"
  machine: "4px"
  compact: "5px"
  sm: "6px"
  nav: "8px"
  md: "10px"
  lg: "14px"
  round: "50%"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "22px"
components:
  button-action:
    backgroundColor: "transparent"
    textColor: "{colors.instrument-white}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "38px"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.instrument-white}"
    rounded: "{rounded.md}"
    padding: "12px"
  search-field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.instrument-white}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "38px"
---

# Design System: GROUND//RCA

## Overview

**Creative North Star: "The Incident Observatory"**

GROUND//RCA is a dense operational instrument used by an on-call engineer in a dim room during a live incident. The system is evidence-first, calm and formidable: causal ordering, competing hypotheses and exact source lineage dominate the composition, while generated narrative remains subordinate.

Grafana contributes operational density, Linear contributes command discipline, and Apple visionOS contributes material restraint. The system rejects Dribbble crypto trading dashboard concept shots, chat-first AI copilots, Hollywood cybersecurity operations walls and decorative visionOS clones.

**Key Characteristics:**

- Dense tri-pane desktop topology that becomes diagnosis-first single-column flow on mobile.
- Opaque evidence and telemetry surfaces with glass reserved for the top control plane.
- Status expressed through icon, text and color together.
- Real measurements carry method and observation time; missing instruments say so explicitly.
- Responsive 150–250ms state feedback with no page-load choreography.

## Colors

The palette is a neutral dark-room instrument with one operational teal anchor and sparse semantic colors.

### Primary

- **Operational Teal:** primary actions, current selection, live measurements and focus. It never becomes decorative atmosphere.

### Secondary

- **Verified Green:** supported claims, valid audit state and passed controls.
- **Review Amber:** human approval, partial controls and missing instrumentation.
- **Blocked Red:** contradicted claims, severity and unsafe states only.

### Neutral

- **Void:** application background and deepest separation plane.
- **Instrument Surface:** stable evidence, tables and task panels.
- **Raised Instrument:** selected evidence and compact internal state.
- **Instrument White:** headings and critical values.
- **Telemetry Text:** body text and machine descriptions.
- **Muted Signal:** secondary labels and measurement provenance.
- **Divider:** one-pixel structural separation.

**The Ten Percent Signal Rule.** Operational teal and semantic colors together occupy no more than ten percent of the resting screen.

**The Dark Room Rule.** Dark surfaces exist for low-light incident work; purple cyber gradients, neon haze and decorative color fields are prohibited.

## Typography

**Display Font:** IBM Plex Sans (system-ui fallback)

**Body Font:** IBM Plex Sans (system-ui fallback)

**Label/Mono Font:** IBM Plex Mono (ui-monospace fallback)

**Character:** A single technical-humanist sans keeps product controls familiar. Mono marks machine evidence, not product personality.

### Hierarchy

- **Headline** (500, 1.35rem, 1.2): page-level AI Ops and Architecture titles only.
- **Title** (500, 0.88rem, 1.35): panels, hypothesis names and control groups.
- **Body** (400, 0.78rem, 1.55): explanations capped near 74 characters where prose is present.
- **Label** (500, 0.68rem, 1.4): compact operational controls and evidence metadata.
- **Machine** (400, 0.72rem, 1.4): trace IDs, ports, timestamps, checksums and measured values.

**The Evidence Type Rule.** IBM Plex Mono identifies machine evidence only; paragraphs, buttons and headings remain IBM Plex Sans.

## Elevation

The system uses tonal layering and one-pixel separators instead of drop shadows. Blur appears only on the sticky top control plane because that surface floats above scrolling evidence. Evidence panels remain optically stable and opaque.

**The Semantic Glass Rule.** If removing transparency does not remove information about layer or focus, the surface must be opaque.

**The No Ghost Card Rule.** Never pair a one-pixel border with a wide soft shadow. Structural borders are sufficient.

## Components

### Buttons

- **Shape:** compact controlled corners (6px) with a minimum 38px desktop height and 44px touch intent where space permits.
- **Primary:** transparent surface with Operational Teal outline; primary actions never use a filled neon slab.
- **Hover / Focus:** quiet teal surface tint in 160ms; a two-pixel Operational Teal focus ring remains visible outside the control.
- **Disabled:** reduced opacity plus explicit explanatory copy; disabled state is never color-only.

### Chips

- **Style:** chips are reserved for severity, evidence level and machine status; corners stay 4–5px rather than pills.
- **State:** every chip carries an icon or text label alongside color.

### Cards / Containers

- **Corner Style:** evidence panels use 10px; dense internal units use 6px; no card exceeds 14px.
- **Background:** Instrument Surface for task planes, Raised Instrument for selection or grouped evidence.
- **Shadow Strategy:** no shadows; see Elevation.
- **Border:** one-pixel Divider, strengthened only for active or semantic states.
- **Internal Padding:** 8px for dense evidence, 12px for hypotheses, 22px for page shells.

### Inputs / Fields

- **Style:** 38px Instrument Surface, one-pixel Divider and 6px corners.
- **Focus:** border changes to Operational Teal and receives the global two-pixel focus ring.
- **Error / Disabled:** readable semantic text plus icon; placeholder text retains body-text contrast.

### Navigation

The sticky translucent top control plane contains the Proof Aperture lockup, evidence search, three view controls and live deployment state. Active views use a raised neutral surface, not brand-color fill. At the narrow breakpoint the lockup becomes the symbol alone, text labels become accessible icon controls, and the diagnosis precedes workflow metadata.

### Identity

The **Proof Aperture** is the product mark: four open corners define the bounded evidence context, the upper node represents a cited decision, and its causal stem resolves at the root-cause node. Operational Teal appears only inside the active decision node. The mark remains legible at 16px, works in monochrome, and is paired with live IBM Plex Mono text rather than rasterized lettering.

### Incident Time Machine

Evidence rows are ordered by valid time, not ingestion time. Each row combines timestamp, source-type icon, source ID and evidence span; selection changes the full background and updates the proof inspector.

### Hypothesis Arena

Supported, contradicted and insufficient explanations use complete one-pixel semantic borders, text verdicts and icons. Competing explanations remain adjacent on desktop and stack on mobile.

## Do's and Don'ts

### Do:

- **Do** put the causal timeline, challenged alternatives and proof chain ahead of generated prose.
- **Do** show `Not instrumented`, `Not configured` or `Not established` when measurement evidence is absent.
- **Do** attach sample count, method and observation time to p50/p95 latency.
- **Do** keep glass limited to the top control plane and provide an opaque fallback.
- **Do** make status non-color-dependent and preserve visible keyboard focus.
- **Do** compose responsively: diagnosis first, then workflow and proof on narrow screens.

### Don't:

- **Don't** imitate Dribbble crypto trading dashboard concept shots with neon glows, ornamental charts, unreadable glass cards or invented metrics.
- **Don't** make a chat-first AI copilot the primary surface.
- **Don't** create a Hollywood cybersecurity operations wall with decorative topology, constant motion or red-alert theatre.
- **Don't** create a decorative visionOS clone by applying blur to every panel.
- **Don't** use gradient text, side-stripe alert borders, giant hero metrics, repeated identical card grids or 32px-plus card radii.
- **Don't** claim cloud, model, cost, quality, drift or business outcomes without executable evidence.
