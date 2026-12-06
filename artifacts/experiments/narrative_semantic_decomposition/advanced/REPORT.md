# Advanced semantic study — closed historical Development

## Gain diagnosis

Few-Shot + Semantic changed nine of 43 decisions relative to Few-Shot at 0.50. Six decisions moved to the historical label: three Right-wing and three Left-wing, from Star Parker (3), Mona Charen (2) and Susan Estrich (1). Three correct decisions became incorrect, all Left-wing, from Charen (2) and Estrich (1). All nine baseline probabilities were within .02 of the cutoff. A source reconsidering the prospects of Democratic Socialists moved from .5184 to .4979; a source criticizing a government compensation fund moved from a correct .4979 to an incorrect .5169. These are provisional labels, and individual texts and scores are retained locally.

| Model or control | Train held-author F1 | Development F1 | Development AUC |
|---|---:|---:|---:|
| Few-Shot | .359 | .552 | .478 |
| Single TF-IDF | .310 | .639 | .483 |
| Two independent unit-normalized channels | .356 | .597 | .455 |
| Separate vocabularies, joint L2 normalization | .310 | .639 | .483 |
| Single channel without L2 normalization | .247 | .576 | .498 |
| Split narrator / quote / semantic | .530 | .464 | .532 |
| Context-weighted quote channel | .426 | .511 | .487 |
| Random equally sized role partition | .416 | .488 | .502 |
| Original + Few-Shot + Semantic | .323 | .597 | .461 |
| Drop final sentence | .329 | .465 | .398 |

Single and jointly normalized separate vocabularies gave the same class decisions and AUC, despite 8,130 and 8,035 features, respectively. The extra cross-boundary bigrams are therefore unnecessary for matching this result. Equalizing both branch norms changes their relative weight and classifier regularization. Different branch scaling accounts for the observed split-versus-single metric difference in this counterfactual, without establishing why the representation predicts better on this group.

Development mean whitespace-token count grew from 57.0 to 114.7. The shuffled, literal duplication and random emphasis controls matched this length exactly. Literal duplication reached .533. In 20 pre-specified random emphasis repeats, the mean was .572 and the range .502–.687, so one random control exceeded the semantic score. Shuffled semantic features averaged .507 with range .416–.590. This supports distinguishing meaningful representation from arbitrary weight changes, but does not establish independence of evidence or prove a semantic mechanism. The shuffled control is a count-preserving donor approximation, not exact word-frequency matching.

Train held-author threshold selection retained .50 for Few-Shot and selected .53 for Single. The latter reduced Development F1 to .377. Train-only Platt slopes for both were negative; the predeclared monotone gate declined calibration instead of learning a label inversion. Under an outcome-aware Development-only sweep, the baseline ceiling was .597 and Single reached .660. These ceilings are descriptive, not selection. Brier score changed from .254 to .256, and AUC from .478 to .483. The evidence does not establish better discrimination or calibration. [Results](results.json) · [Descriptive threshold curve](threshold_curve.json)

## Protection and integration

The adapter represents exact quote and reporting spans, explicit author endorsement, rejection and qualification, local negative cues and unresolved scope, and lexical markers of modality, causality, time, responsibility, legitimacy, state roles, value and irony. The scope and ordinal support are heuristic. When the model cannot determine ownership or a quoted claim's function, the text remains protected. The interface is build(source_id,text), token_roles(text,mask), gate_candidates(mask,candidates). Candidate spans require both a score at least .85 and explicit permission from the evidence mask; protected overlap or unresolved role causes abstention. No gold label or classifier output enters extraction.

Eight interface checks passed, including matched vocabulary with reversed local commitments, direct and indirect attribution, scope cues and an injected high-suspicion overlapping candidate. The private export includes 278 masks with original and rewritten offsets. All natural passages abstained from hard text edits. A synthetic editorial wrapper passes the structural gate. As a result, the hard-mask random control has budget zero on this corpus and is uninformative. The active intervention is a fixed .35 attenuation of the quote channel while retaining that channel alongside semantic and narrator channels. This is a sensitivity test of role weighting and does not characterize quotations as noise. It was within the Development F1 range of the 20 random partitions and lost to the semantic single channel. No revised selection was made using these comparisons.

## Relevant work and distinction

- Quotation-to-speaker linkage and target-specific commitment are separate established problems. The present adapter is a conservative integration experiment rather than a new solution to either. [Muzny et al.](https://aclanthology.org/E17-1044/) · [Mohammad et al.](https://aclanthology.org/S16-1003/)
- Rationales can be human evidence or a model-sensitive subset. The two concepts require different evaluation. The protection mask marks candidate evidence even when its effect on the classifier is unknown. [ERASER](https://aclanthology.org/2020.acl-main.408/) · [Rationalizing Neural Predictions](https://arxiv.org/abs/1606.04155)
- Robustness to a paired input change does not establish a nuisance feature independent of the label. Compare meaning-preserving interventions with placebos and held-author evaluation. [Shortcut Learning](https://doi.org/10.1038/s42256-020-00257-z) · [Counterfactual Invariance](https://arxiv.org/abs/2106.00545)
- The candidate research contribution is a modular, abstaining narrative protection mask with crossed political-source evaluation and normalization controls. It is a hypothesis about useful integration, not a demonstrated accuracy gain.

## Block-mass diagnostic and external window audit

When the independently weighted TF-IDF blocks are normalized jointly, semantic features account for 41.7% of squared norm on Development; the 10th and 90th percentiles are 29.5% and 54.5%. Independently normalizing each block to unit length essentially equalizes this mass, then changes global scale. Vocabulary is 6,575 lexical and 1,460 semantic features in the disjoint representation. The paired AUC delta interval was [-.067, +.068] with four author clusters. This is modest sensitivity evidence from Development. [Block masses](block_mass.json)

All 79 windows matched exactly at Unicode character offsets to the Development article bodies. Fifty-three had reporting/quotation without an explicit resolved author commitment under our shallow guard, eight began with potential anaphora or contrast, two had incomplete closing punctuation, and one contained a publisher footer with author identity. Flags overlap. Twenty had none of these flags. These are selection-quality diagnostics rather than labels.

A contextual manual AI review covered 22 decisions: two Right-wing proposals, 11 Ambiguous, six Insufficient Evidence, and three exclusions (an identifying footer, a duplicate already considered, and a byline exposed in adjacent context). The 19 eligible items were exported, with bylines and adjacent contexts removed from the blind handoff. The two binary proposals have neither independent agreement nor human gold. A source's adjacent context may clarify a frame but its evidence cannot be silently added to the selected window, as with a passage that described scholarship eligibility and only stated the writer's policy judgment later.

Two actual crossed frame candidates were added locally. One author used a constitutional individual-rights frame in a gun-control passage and prosecutorial independence in a different passage. A shared subject, El-Sayed, was framed through rejecting inference from religious identity in one passage and his reported position about terrorism in another. The candidates express different frames. A defensible within-author pair of opposite binary labels remains unconfirmed. All data remain Development. [Quality audit](external_audit.json) · [Context review](context_review_summary.json)

An exact additive decomposition of the nine Development flips separated the new semantic tokens, any bridge bigrams, the changed lexical contribution, and the intercept. The semantic component aligned with the direction of all six corrections and all three harms. Its mean absolute logit contribution was .0476 on corrections and .0432 on harms, compared with .0090 and .0190 for the change in the lexical contribution. Bridge bigrams contributed zero in these cases. The semantic terms therefore directly changed these logits, including the harmful changes. Neither this decomposition nor the identical joint-normalization scores establish that the terms capture valid narrative evidence. [Gain decomposition](gain_decomposition_summary.json)
