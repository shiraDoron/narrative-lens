# Model versions

The common evaluation uses the integration branch's balanced logistic regression
with liblinear, seed 7, default C=1, and Original word unigram/bigram TF-IDF with
sublinear term frequency and minimum document frequency 2. Vocabulary, IDF,
standardization and penalties are fit inside the training partition.

V1 and V2 use their respective historical feature-score implementations under
fixed replay settings and nested selection of three hard-removal rates. V3 grid
and seeds are in configs/feature_noise_v3.json. Its Few-Shot arm fits Original
and scores rewritten text. Additional fixed arms fit Few-Shot and score Original
or Few-Shot. Paraphrase, Uniform and Fixed Template fit and score in their
respective representations.
The annexed semantic arm concatenates archived semantic tokens to full text;
the V3 semantic mask instead weights terms using evidence spans. The weightings
and concatenation are different algorithms. The style controls use punctuation,
sentence length and text length, lexical diversity, English stop-word frequencies
explicit syntax proxies, and optional pretrained POS and dependency distributions.

The conditional author prototype uses author only for fit-time within-label
centroid contrasts. Known-author probes use one-versus-rest logistic regression
and a distinct stratified document split. Archived rewriting prompts and model
configurations remain in their respective experiment folders. Missing prompt or
model versions are marked unknown in the registry.

The V2 evidence adapter under `artifacts/experiments/narrative_semantic_decomposition/advanced/`
is distinct from `src/neutralization/semantic_decomposition/semantic_mask.py`:
the former uses source offsets and a conservative edit gate, the latter protects
features from cached claims. They are not interchangeable. The synthetic LLM
pilot records the exact GGUF and runtime hashes in its results; it provides no
real-text preservation accuracy.
