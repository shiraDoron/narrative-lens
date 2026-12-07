# Direct English rewrite pilot

## Writer and instructions

Writer: the Codex assistant in this conversation, running in the GPT-6 model family. No exact deployment ID, checkpoint hash or decoding configuration is exposed in this session. The output is recorded verbatim in assistant_rewrites.json and direct_repairs.json. No calls to Qwen generated or altered these candidates.

The first pass used instructions from the conversation and was written directly from the source, without the 13 fields. There was no separate API prompt. The operational instructions for that pass are recorded below as a reconstruction, not a verbatim hidden prompt.

> Rewrite the English source directly in one paragraph using declarative sentences and a consistent register. Put the claim before supporting details and qualifications where possible. Explicitly retain who claims what, strength of stance, uncertainty and attribution. Preserve factual details, numbers, causal relationships and quoted wording where the words matter. Do not add information, labels or headings.

The second pass used the same instructions, with a concrete format: three declarative sentences, explicit author attribution for evaluative claims, retain modal force and opposition, preserve context for actors and the strength of quoted judgments. Observed errors from the earlier pilot were known during writing. The second pass is a development revision, not an independent held-out test.

## Evaluation procedure

The Qwen judge was a separate process with only source and candidate as contents. Variant identity, author labels and narrative labels were excluded from its prompts. Inputs were randomized. The equal and reversed controls were specified before scoring. Qwen also generated the historical baseline; that baseline has a self-judging dependency. The separate DeBERTa audit does not have that dependency. Qwen checkpoint identifiers, seed and exact audit instructions are in direct_audit_metadata.json and direct_audit_v2_metadata.json. Raw judgments, including invalid or contradictory responses, were retained. DeBERTa's open-response alternative here is a classification model, with scripted premise/hypothesis comparisons rather than a generation prompt. Its exact local revision and individual test claims appear in direct_axis_audit.json.

Pairwise convergence is the average of the six distances between the four candidates in the existing feature space, with dimensions scaled on the 96 Train originals. Distance to source is the average matched distance. The features are surface proxies and include length, punctuation, function words and lexical diversity. A short, standardized boilerplate can improve these metrics without providing strong evidence of generalization.
