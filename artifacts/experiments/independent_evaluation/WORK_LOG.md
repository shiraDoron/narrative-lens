# יומן עבודה – ביקורת עצמאית (סבב נוכחי)

- שלב 1: סנכרון גיט; HEAD = origin/main = ff2b40c.
- שלב 1: תוקן ייבוא `run` ב-`narrative_aware_noise/noise.py` (נתיב ל-`uniform_style_20261130`). זה השינוי היחיד בקוד של מודל 1.
- שלב 1: `noise.py` רץ מחדש ל-`local/noise_repro_check`: זהה בייטים ל-`local/noise/`.
- שלב 1: `deep.py` רץ מחדש ל-`local/deep_repro_check`: `private_development_audit.json` זהה בגיבוב.
- שלב 1: נמצא ש-seeds זהים (liblinear + random_state קבוע); נשמר `reproduction/baseline_summary.json`.
- שלב 2: `validity_audit/few_shot_gain.py` הורץ; נשמר `few_shot_gain/few_shot_gain_results.json`.
- שלב 2: אומתו ששת המקרים שמודל 1 תיקן (כולם Left-wing, p(Right) ∈ [0.47, 0.52]).
- שלב 2: רגישות לסף נבחרה מ-Train LOAO בלבד (0.46 ל-Original, 0.47 ל-Few-Shot).
- נדחה/לא בוצע בסבב זה: Controlled Few-Shot 62/113, 100 כותבים חדשים, שיטת נטרול ברמת מאפיינים, טקסונומיית טעויות, סקירת ספרות. ראו `NEXT_STEPS.md`.
- ללא גישה ל-Test. ללא שינוי בשכתובים, בתחזיות או במודלים של מודל 1.
- ניתוחים שנעשו לאחר חשיפה לתוויות/תחזיות אינם עיוורים (ששת המקרים, ה-Few-Shot gain).

## יחידת עבודה: feature_noise_neutralization (עדיפות 1)

- נוצר `feature_noise_neutralization/feature_noise_neutralization.py`: ציון רעש (מחבר, רגישות לזוג, אי-יציבות, שגיאות OOF) עם הגנה על מאפיינים נרטיביים, ושיטות: remove, shrink, adaptive_reg, pair_stability, standard_reg.
- נוצר `run_experiment.py`: בחירת פרמטרים ב-Train LOAO בלבד; Dev מדוד פעם אחת על הקונפיג שנבחר; ablation מחושב ב-Train LOAO.
- תוצאות Train LOAO (macro-F1 / AUC): Original 0.438 / 0.383; remove_q0.1 (נבחר) 0.438 / 0.369; Few-Shot pipeline 0.500 / 0.451.
- Ablation ב-Train LOAO (remove_q0.1): ללא מחבר 0.391, ללא רגישות-זוג 0.416, ללא אי-יציבות 0.410, ללא שגיאות 0.430, ללא הגנה 0.473.
- הערה: ללא הגנה נראה טוב יותר ב-Train (0.473) מאשר עם הגנה (0.438). לא תוקן בשלב זה, כי זו מסקנה שמחייבת בדיקה מחודשת בתוך הקפלים.
- Dev (קונפיג שנבחר ב-Train): remove_q0.1 F1=0.507, AUC=0.541. זה לא נתמך ב-Train, כי ב-Train הקונפיג שווה ל-Original. יש להתייחס לשיפור כחשוד עד לאישור.
- הודפסו תוצאות Dev של כל הקונפיגים לתצוגה בלבד; הבחירה נעשתה רק ב-Train. pair_stability_s8.0 נראה טוב ב-Dev (F1=0.602) אך לא נבחר, ואסור לקדם אותו על בסיס Dev.
- ב-Train LOAO, Original מציג AUC=0.383 (מתחת לאקראי). זה דורש בדיקה לפני שימוש במספר הזה.
- אזהרות ROC/confusion בקפלים עם מחלקה יחידה הן צפויות (מחברים עם תווית אחת).
- טרם בוצעו: Author-identification probe, בדיקות יחידה, השוואה ל-Calibrated Original עם סף/כיול מחוץ לקפל, ניתוח 23 הטעויות, ו-semantic_decomposition.
