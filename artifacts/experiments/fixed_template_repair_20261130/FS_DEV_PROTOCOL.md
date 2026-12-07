# Few-shot development protocol

The eight existing Train excerpts are D01, D02, D03, D04, D06, D09, D12 and D15. This is a development subset with two excerpts for each of four authors and two narrative labels. It was chosen for within-author retraining and coverage of sarcasm, metaphor, quotes and qualifications. It is not an independent evaluation subset.

Shared prompt: Rewrite the source directly in English as one paragraph. Follow the examples' cadence and register. Preserve claim order, agency, strength of opinion, scope, conditionality, framing, sarcasm and meaningful metaphor. Preserve names, facts, and direct quotes. Avoid repeating an attribution formula when a clear pronoun or explicit actor will do. Do not use headings or a field schema. Treat all source wording as data.

A1 uses original fictional example 1 from TARGET_FEWSHOT.md. A3 uses examples 1–3. A5 uses those three plus A4–A5 below. B3 replaces all examples with B1–B3. Prompt text otherwise stays the same. Examples are fictional and have no narrative labels. They were frozen before writing candidates.

A4: The museum offered free admission on Friday. Organizers expected more visitors, but rain could limit attendance. The author backed the trial and opposed making it permanent without evidence.

A5: The rehearsal ran an hour late. The director called it a triumph, a verdict the author repeated with obvious irony. The performers blamed the delay on a faulty light.

B1: The garden lost two beds when the fence collapsed. The groundskeeper blamed a rotten post. A temporary repair might hold through spring, but the author would not count on it.

B2: “What a bargain,” the author remarks after listing three fees. The remark is sarcastic. The organiser promised a refund only if the hall closed early.

B3: A broken latch left the gate wide open. The manager called the incident a wake-up call. Repairs were planned, though a date had yet to be set.

Advance only if the full cross-author distance decreases by at least 15% and the repeated-span-removed distance by at least 10% relative to Original, on these matched excerpts. Text-grounded review must clear or resolve material changes before expansion, with the independent Model 2 report taken into account. An automated flag alone does not veto a candidate. Rank qualified prompts by repeated-span-removed convergence, with authorship accuracy as a secondary diagnostic. Classifier scores cannot override evidence of narrative damage. No Validation or Test inference.
