# UI design decisions still required

The command-center UI is intentionally paused before visual implementation because the product design workflow requires user-confirmed context rather than guessed styling.

The known product facts are:

- default register hypothesis: **product**;
- primary user: an on-call engineer investigating a distributed-system incident;
- primary task: move from alert to cited, safely actionable diagnosis;
- required surfaces: Incident Time Machine, Hypothesis Arena, Proof Chain and Safe Replay Lab;
- accessibility baseline proposed: WCAG 2.2 AA, keyboard access, non-color status cues and reduced-motion support.

Still awaiting confirmation:

1. Is the primary surface a dense operations dashboard, with the recruiter landing/readme secondary?
2. Are the intended personality traits **evidence-first, calm, formidable**, or should they change?
3. Should WCAG 2.2 AA be the committed accessibility target?

No `PRODUCT.md` or `DESIGN.md` should be created until these answers are confirmed.
