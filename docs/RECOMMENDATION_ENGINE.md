# Recommendation engine

Recommendations are deterministic suggestions. The service returns at most one per active tracked skill and includes a reason and appropriate action. Dashboard shows the five highest-priority suggestions. The paginated API provides the full list, ordered by priority, skill name and tracked ID.

- A skill with a published assessment and no qualifying baseline receives an initial skill-check suggestion.
- A skill with a qualifying result and a due date from an enabled schedule receives a reassessment suggestion when a published assessment is available.
- With no schedule, a qualifying result in a high or critical band or beyond the evidence recency window can prompt a reassessment.
- Elevated risk otherwise prompts review. A baseline below the assessment's passing threshold prompts foundational review. The explanation includes the existing due date or disabled status where applicable.
- For other skills, a practice gap of 14 days or more, or no recorded practice, prompts planning a practice session. Recent practice prompts maintaining the routine. The API includes total time, sessions and distinct active UTC dates in the previous 28 days so users can see the context.

The engine reads existing intervals, due dates and disabled preferences. It creates no assessment schedules and writes no preferences. An initial assessment recommendation is an on-demand action. The same suggestion remains stable while its input state remains the same. Archiving removes the skill from recommendations, keeping saved history.
