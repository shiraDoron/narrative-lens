# Evaluation methodology

Each outer fold holds out two authors, with both labels required in fit and held-out
partitions. For each V3 family, inner LPAO chooses a parameter by pooled macro-F1,
breaking ties by Brier loss. Fixed replay arms use their named settings throughout.
Their comparisons describe observed outcomes under those settings.

Pooled ROC-AUC first averages the held-out probability of each source across
eligible folds and then ranks sources. Within-fold ROC-AUC ranks observations
under a single fitted model and is summarized by the unweighted mean and median
over eligible folds. Both estimands are reported. Accuracy, balanced accuracy,
Macro-F1, MCC and Brier use one averaged score per source, with a 0.5 decision
threshold for threshold metrics. Fold deltas use Original on the same held-out rows.

The 24 pairs overlap in both training and held-out observations. Their ranks,
deltas and distribution are descriptive. An ordinary independent-fold test would
understate uncertainty. Most authors contribute one label, so discrimination
between paired authors can raise within-fold AUC without reliable narrative
identification within a writer. Froma Harrop provides the only mixed-author panel.
Its pooled AUC remains exploratory because the sample is small.

The conditional penalty adds (lambda / 2) times the sum of squared logits of
weighted author-minus-label feature centroid contrasts to balanced logistic loss.
The paired penalty uses Original-minus-Few-Shot feature contrasts. Both take only
the document at inference. The separate known-author probe holds out documents
from known writers. Its scalar-score variant probes author information in the
cross-fitted narrative score and does not measure every feature in the model.
Style features can correlate with both topic and narrative. None of these
associations identifies a causal shortcut.
