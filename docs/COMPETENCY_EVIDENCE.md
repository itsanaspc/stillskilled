# Competency evidence

StillSkilled stores three distinct kinds of competency information.

| Record | Meaning |
| --- | --- |
| Portfolio proficiency | An editable personal rating on a five-level scale |
| Practice history | Activity reported for a tracked skill |
| Evidence entry | A dated observation with a fixed source and optional notes |

Users can record self-reported evidence with a level from 1 to 5. This creates a new dated record while keeping the current portfolio rating independent. The API determines the source from the operation. It rejects client fields for source, owner, verification, or linked skill, and provides no update or delete endpoint for evidence. Administrators can inspect records in a view-only listing.

The database reserves an assessment source with a value range of 0–100 for later server-generated grades. Phase 3 provides no path for users to submit grades or convert self-reports into verified evidence. Assessments currently available in the demo remain browser-local and are labelled simulated. A real workspace without assessment evidence shows **Not yet assessed**.

The next assessment phase should link evidence to a trusted assessment attempt, versioned rubric, and grading decision. Provenance and any correction policy should be designed before grades are presented as demonstrated competency.
