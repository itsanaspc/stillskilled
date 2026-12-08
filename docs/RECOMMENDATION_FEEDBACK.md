# Recommendation feedback

Members can record helpful, not helpful, too easy, too difficult, already familiar, not relevant and prefer another format. Feedback is tied to an owned learning item. Repeating an identical most-recent choice is idempotent. Changing a choice appends an event. Resetting feedback marks a cutoff for future recommendations and preserves event history.

The most recent applicable choice per recommendation contributes +6 for helpful, −12 for not helpful, too easy or too difficult, −20 for already familiar or not relevant, and −8 for prefer another format. An active prefer-another-format signal deducts a further 4 points from recommendations in that format. The engine considers the latest 200 post-reset feedback events. Feedback affects operational ranking exclusively and is excluded from research exports.

