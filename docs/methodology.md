# Evaluation methodology

Each outer fold holds out two authors, with both labels required in fit and held-out
partitions. For each V3 family, inner LPAO chooses a parameter by pooled macro-F1,
breaking ties by Brier loss. Fixed replay arms use their named settings throughout.
Their comparisons describe observed outcomes under those settings.

Pooled fold-row ROC-AUC ranks unequally repeated source/fold observations (510).
Equal-source pooled ROC-AUC first averages each source's held-out probabilities
across its eligible folds and then ranks the 96 equally weighted sources. Within-fold ROC-AUC ranks observations
under a single fitted model and is summarized by the unweighted mean and median
over eligible folds. All three estimands are reported. Accuracy, balanced accuracy,
Macro-F1, MCC and Brier use one averaged score per source, with a 0.5 decision
threshold for threshold metrics. Fold-row aggregate threshold metrics are available separately. Fold deltas use Original on the same held-out rows.

The 24 pairs overlap in both training and held-out observations. Their ranks,
deltas and distribution are descriptive. An ordinary independent-fold test would
understate uncertainty. Most authors contribute one label, so discrimination
between paired authors can raise within-fold AUC without reliable narrative
identification within a writer. Only one writer provides a mixed-author panel; individual details remain local.
Its pooled AUC remains exploratory because the sample is small.

The conditional penalty adds (lambda / 2) times the sum of squared logits of
weighted author-minus-label feature centroid contrasts to balanced logistic loss.
The paired penalty uses Original-minus-Few-Shot feature contrasts. The feature-wise variant penalizes the coefficient for each feature in proportion
to its own sum of squared conditional author contrasts. All take only
the document at inference. Logistic penalty strengths are fixed comparative
settings. The separate known-author probe holds out documents
from known writers. Its scalar-score variant probes author information in the
cross-fitted narrative score and does not measure every feature in the model.
Style features can correlate with both topic and narrative. None of these
associations identifies a causal shortcut.
