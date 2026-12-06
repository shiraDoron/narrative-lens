# NEXT_STEPS_MODEL1

נקודת ההמשך המדויקת לאחר סבב הביקורת העיוורת וההשוואה לתוויות מודל 2.

## חסמים שנמצאו
1. אין תוויות בינאריות מוסכמות בין מודל 2 לבין הביקורת שלי (0 מתוך 110). לכן ההערכה של ארבעת תרחישי Original/Few-Shot על קונצנזוס לא ניתנת להרצה כרגע.
2. תוויות ה-AI של מודל 2 הן כמעט כולן U (94/110). אלו אינן תוויות אנושיות.
3. קובץ התחזיות החיצוני מכיל רק Original/Original ו-FewShot/Original על D.

## צעדים הבאים לפי עדיפות
1. ביקורת אנושית על 87 אי-ההסכמות (`human_review_queue.jsonl`, לא בגיט). לאחר מכן לחשב מחדש את מספר התוויות הבינאריות המוסכמות.
2. הסרת כפילויות: D026=E05, D045=E04, D055=E01, D066=E03. לתקן את תכנון הבקרה המוצלבת (X002/X003/X008 ו-X001/X005).
3. Feature Noise V3 עם Nested Leave-One-Author-Out ב-Train בלבד. להשוות: Hard Removal, Soft Weighting, Adaptive Regularization, Pair Stability, Counterfactual Consistency. להוסיף בדיקות.
4. Author-invariant prototype (Conditional author regularization או Pair-based invariance), עם Author probe לפני ואחרי.
5. תיקון `noise.load()` כך שלא יטען את Test לזיכרון.
6. בדיקת שישה תיקוני Few-Shot על בסיס השוואת לוגיטים.

## כללים שנשמרים
- לא לפתוח את ה-Test הסופי.
- לא לבחור פרמטרים לפי Development.
- לא לגעת בקוד, בתחזיות או בפיצולים של מודל 1 ושל מודל 2.
- לא להעלות טקסטים מלאים, ציטוטים או החלטות ביקורת פרטניות לגיט.
