# Review design choices

Compare the patch with the smallest change that meets the current contract. Use callers, tests and project conventions to establish what must stay stable.

- **YAGNI** — Which requirement or existing caller needs the new option, dependency or extension point? Check compatibility and documented commitments before proposing removal.
- **KISS** — Could an existing helper, a guard or a direct data flow preserve the same behavior with fewer moving parts? Keep complexity that protects ordering, error recovery or clarity.
- **SOLID** — Check the affected boundary. Do unrelated responsibilities change together? Does a new variant force edits across consumers? Can implementations honor the same results and errors? Do callers depend on unrelated methods or concrete infrastructure? Suggest a new interface only when it resolves demonstrated coupling.
- **DRY** — Look for copies of the same rule that can drift. Compare defaults and failure behavior before sharing code. Similar syntax in independently evolving policies can justify separate implementations.

Check the cost of the proposed simplification too. For example, two validators may share syntax while accepting different empty values. Extracting one policy would couple their behavior. If both enforce the same contract and one missed a fix, point to the divergent case and the existing rule to reuse.

Report the trigger, consequence and smallest useful change once, even when several principles apply. Omit speculative refactors and preference-only comments.
