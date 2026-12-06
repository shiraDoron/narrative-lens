# Semantic extraction protocol — v2

The extractor has only text and syntactic analysis inputs. Return verb-centred candidate spans, grammatical subject, reporting owner if explicit, separate author commitment, and structured values, responsibility, state role, causality, legitimacy, modality, negation and rhetoric hints. Do not infer endorsement of unmarked quoted claims. Preserve character spans as the evidence contract. Use ordinal support flags: explicit span, heuristic cue, or unresolved; these are not calibrated probabilities. Literal past statements about who said what are not ideological labels.

Pre-specified comparison: original, structured tokens, author-voice candidate claims, original plus structure, Few-Shot plus structure, exact evidence spans, and a lead-sentence control with approximately matched evidence word budget. Compare on author-held-out Train and historical Development. Retain individual feature-family ablations. Do not read final Test.
