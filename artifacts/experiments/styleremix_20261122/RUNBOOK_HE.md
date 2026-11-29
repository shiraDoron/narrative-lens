# הרצת StyleRemix על תשעת מקורות ה־Train

## הרשאה למודל הבסיס

1. היכנסי לחשבון האישי שלך ב־Hugging Face ופתחי את דף **Meta-Llama-3-8B**. עייני בתנאים של Meta, מלאי את פרטי הבקשה ושלחי אותה דרך דף המודל. כשהחשבון מורשה, בדקי שאפשר לפתוח את `config.json` תחת Files and versions. ההרשאה משויכת לחשבון שביקש אותה. [דף מודל הבסיס](https://huggingface.co/meta-llama/Meta-Llama-3-8B) · [הוראות Hugging Face](https://huggingface.co/docs/hub/en/models-gated).
2. מאותו חשבון צרי אסימון בעל הרשאת קריאה. אם בחרת fine-grained, סמני הרשאת קריאה ל־public gated repositories שהחשבון קיבל אליהם גישה. הזיני את האסימון ב־Colab Secrets כ־`HF_TOKEN` ואפשרי גישה למחברת. ב־SageMaker אפשר להזין אותו בטרמינל באמצעות `huggingface-cli login` לאחר התקנת הסביבה, ולסרב לשמור אותו כפרטי Git. [יצירת אסימון](https://huggingface.co/settings/tokens) · [סוגי הרשאות](https://huggingface.co/docs/hub/en/security-tokens).
3. הריצי `python run_pilot.py check-access` בסביבה שבה תשתמשי. הפקודה חייבת להוריד את תצורת הגרסה המקובעת באמצעות האסימון, גם אם הקובץ נמצא במטמון. אם מתקבלת 401/403, בדקי שהבקשה אושרה, שהאסימון הונפק מאותו חשבון ושניתנה לו הרשאת קריאה למאגרים מוגבלים. הבדיקה מורידה תצורה קטנה וניתנת להרצה על CPU לפני התחלת חיוב GPU.

## בחירת סביבת GPU

### ניסיונות הרצה ב־Kaggle Free, ‏29.11.2026

- גרסה 2 נעצרה לפני טעינת המודל עם `FileNotFoundError` על `/kaggle/temp`. הוספנו מעבר ל־`/tmp` כשהתיקייה אינה קיימת.
- גרסאות 3–6 שמרו מחברת פרטית עם Internet ו־`NvidiaTeslaT4`, אבל בגרסאות 4–6 כלי ההרצה הדפיס בפועל `PyTorch 2.11.0+cpu; CUDA build None; visible GPUs 0`. בחירת תמונת ברירת המחדל העדכנית ובקשה מפורשת לתמונת ה־GPU הרשמית לא שינו את תמונת ה־CPU שדווחה במטא־דאטה של Kaggle.
- בגרסה 6 הוקדמה בדיקת הסוד כדי לאבחן אותה בנפרד. קריאת Kaggle Secrets נכשלה ב־`Temporary failure in name resolution`. ‏Kaggle לא העביר את האסימון לתהליך, ולכן בדיקת הגישה למודל בסביבה זו עדיין לא בוצעה.
- לא נוצרו פלטים. בדיקת ההמשך היא להפעיל הרצת ניסיון פרטית מהעורך של Kaggle עם מאיץ `GPU T4 x2` ו־Internet, ולבדוק בלוג שהמחברת קיבלה שני התקני CUDA וגישה ל־Secrets. יש להשאיר `SMOKE = True` ו־`REDUCED = False`.

לבדיקה ללא תשלום, [המחברת ל־Kaggle T4 x2](StyleRemix_Kaggle_Free.ipynb) משתמשת ב־FP16, מפצלת את שכבות המודל בין שני הכרטיסים ומורידה מתאמים לתיקייה זמנית בזה אחר זה. ההרצה המלאה מורידה 83.74 GB, עם דרישת סף של כ־24.9 GiB פנויים בתחילת ריצה ללא מטמון. בגרסה המצומצמת מורידים 28.75 GB. היא טוענת את שני המתאמים הפעילים ואת המתאם האחרון בסדר הרשמי, שממנו מתקבלות המשקולות המשותפות הסופיות. הגרסאות מסומנות במניפסט ההרצה ובסיכום ההערכה. שיא הזיכרון בפיילוט עצמו יימדד במחברת.

16 מתוך 16 תצורות המתאמים הרשמיים נגישות ללא אסימון ותואמות ל־`meta-llama/Meta-Llama-3-8B`. בדקתי בגרסאות המקובעות את תצורת LoRA, את מטא־דאטת המשקולות ואת כותרת ה־safetensors בבקשת HTTP Range. כל מתאם מדווח דרגה 16 וכולל משקולות `q_proj` ו־`v_proj`, לצד `embed_tokens` ו־`lm_head` בגודל 128257×4096, התואם להוספת טוקן הריפוד ב־quickstart. כל קובץ שוקל 4.23 GB. סך ההורדה הוא 67.68 GB למתאמים ועוד 16.06 GB למודל, כ־83.74 GB לפני קובצי עזר. במסלול הרשמי חשוב לשמור על טעינת כל 16 המתאמים ובסדר המקורי, כי גם המתאמים שאינם פעילים בשכתוב מכילים משקולות לשכבות המשותפות. מומלץ להקצות נפח של 120 GiB ומעלה ולבדוק שיש לפחות 100 GiB פנויים לפני הורדה ראשונה. טביעות SHA‑256, גרסאות וגדלים נשמרו ב־[checkpoints.json](checkpoints.json). [קוד הטעינה הרשמי](https://github.com/jfisher52/StyleRemix/blob/c999002c4a5e858ac452794b20b896d06137a13c/quickstart.py) · [מאגר המתאמים הרשמי](https://huggingface.co/collections/hallisky/authorship-obfuscation-66564c1c1d59bb62eaaf954f).

| סביבה | תצורה מתאימה | עלות משוערת |
|---|---|---|
| Google Colab אישי | A100, פרופיל High RAM ואחסון פנוי מספיק. בדקי מה הוקצה בפועל. T4 ו־L4 אינם מתאימים למסלול FP32 הזה. | המחיר וחיוב יחידות החישוב מוצגים לחשבון, והקצאת A100 תלויה בזמינות. החשבון לא היה מחובר בזמן הבדיקה, ולכן אין הצעת מחיר אישית מאומתת. [זמינות ומגבלות](https://research.google.com/colaboratory/faq.html) · [מחיר לחשבון](https://colab.research.google.com/signup) |
| Google Colab Enterprise | A100 80 GB ומספיק RAM ודיסק. מתאים כשנדרש runtime עם תצורה ואחסון מוגדרים. | במחירון Iowa, ‏A100 80 GB מופיע ב־$4.71 לשעה לרכיב המאיץ. כ־$4.71–$14.14 לרכיב זה בלבד בתרחיש של 1–3 שעות, בתוספת יתר רכיבי ה־runtime והאחסון. [מחירון](https://cloud.google.com/colab/pricing) · [תצורת runtime](https://docs.cloud.google.com/colab/docs/runtimes) |
| SageMaker AI Studio JupyterLab | `ml.g6e.2xlarge` ב־`us-east-1`, עם L40S ‏48 GB, ‏64 GiB RAM ו־EBS של 120 GiB ומעלה. בדקי מכסת JupyterLab לסוג המופע וגישה יוצאת ל־Hugging Face. | $2.80 לשעה לפי AWS Price List של 22.11.2026. כ־$2.80–$8.40 למחשוב בתרחיש של 1–3 שעות, בתוספת אחסון ועלויות תשתית לפי ההגדרות בחשבון. [מחירון אזורי](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonSageMaker/current/us-east-1/index.json) · [תמיכה ב־Studio](https://aws.amazon.com/about-aws/whats-new/2024/10/amazon-sagemaker-studio-notebooks-g6e-instance-types/) · [מפרט חומרה](https://aws.amazon.com/ec2/instance-types/g6e/) · [מכסות](https://docs.aws.amazon.com/sagemaker/latest/dg/studio-updated-jl-admin-guide-quotas.html) |

זמן הריצה טרם נמדד. 84 GB על קישור של 100 Mbps מצריכים תיאורטית כ־112 דקות להורדה לבדה. שמירת מטמון בין דוגמת הבדיקה לפיילוט חוסכת הורדה כפולה. FP32 דורש כ־32 GB למשקולות הבסיס על ה־GPU, בתוספת שיא טעינת מתאם של כ־4.23 GB, זיכרון עבודה ומטמון הפקה. A100 ‏40 GB עשוי להספיק, בכפוף להרצת בדיקה. L40S ‏48 GB מספק יותר מרווח. היעד לזיכרון מערכת הוא 64 GiB. בסיום יש לעצור את סביבת ה־GPU דרך ממשק הספק. [כיבוי אוטומטי ב־SageMaker](https://docs.aws.amazon.com/sagemaker/latest/dg/studio-updated-idle-shutdown.html).

## פקודות

מתוך הריפו המקומי, יצאי רק את תשעת ה־Original ואת מזהי השורות. שמרי את חתימת ה־SHA‑256 שמתקבלת. בסביבת הענן נדרשים רק `run_pilot.py`, `checkpoints.json` וקובץ הקלט. אפשר להעביר אותם לתיקייה הפרטית של סביבת העבודה. תוויות פוליטיות, פלטי הבסיס והמאגר המלא נשארים מקומית.

```powershell
python artifacts/experiments/styleremix_20261122/run_pilot.py export pilot_inputs.jsonl
```

בטרמינל Linux בענן, כשהקבצים נמצאים בתיקיית העבודה. השתמשי ב־Python 3.11 בסביבה נפרדת. התקנת PyTorch CUDA 12.1 שלהלן היא תצורה מוצעת להרצה מלאה, שטרם נמדדה על GPU.

```bash
python3.11 -m venv .styleremix
source .styleremix/bin/activate
python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
python -m pip install transformers==4.39.3 peft==0.10.0 accelerate==0.28.0 \
  huggingface-hub==0.23.5 tokenizers==0.15.2 safetensors==0.8.0 numpy==1.26.4
python -m pip check
git clone https://github.com/jfisher52/StyleRemix.git official-styleremix
git -C official-styleremix checkout --detach c999002c4a5e858ac452794b20b896d06137a13c
export HF_HOME="$PWD/hf-cache"
mkdir -p "$HF_HOME"
nvidia-smi
free -h
df -h "$HF_HOME"
```

ב־SageMaker, אחרי הגדרת האסימון, הריצי בטרמינל את בדיקת הגישה ואת דוגמת הבדיקה.

```bash
python run_pilot.py check-access
python run_pilot.py smoke --upstream official-styleremix --output smoke
```

ב־Colab, אפשר להשתמש ב־`%%bash` לפקודות ההתקנה. להפעלת פקודות Python שמצריכות אסימון מ־Colab Secrets, השתמשי בתא Python והעבירי אותו לסביבת התהליך בלי להדפיס אותו.

```python
from google.colab import userdata
import os
import subprocess

env = dict(os.environ, HF_TOKEN=userdata.get("HF_TOKEN"),
           HF_HOME=os.path.abspath("hf-cache"))
subprocess.run([".styleremix/bin/python", "run_pilot.py", "check-access"],
               env=env, check=True)
subprocess.run([".styleremix/bin/python", "run_pilot.py", "smoke",
                "--upstream", "official-styleremix", "--output", "smoke"],
               env=env, check=True)
```

ודאי שלדוגמת המחברים נוצר `smoke/run_manifest.json`, שהפלט שימושי וששיא הזיכרון מתאים. אחר כך הריצי את כל התשעה באותו מטמון. ב־Colab העבירי את אותם ארגומנטים לקריאת `subprocess.run` עם `env` מהתא הקודם.

```bash
python run_pilot.py run --upstream official-styleremix --inputs pilot_inputs.jsonl \
  --output pilot-run
```

הסקריפט קורא ישירות ל־`quickstart.remix` ושומר על התבנית, שרשור LoRA, סוג ההפקה ומגבלות הטוקנים של המחברים. קיבעתי מראש seed ‏42 ושני סליידרים, מילות תפקוד ‎+0.7 ורמת קריאה ‎−0.7, כפי שנעשה בבדיקת ההפעלה הקודמת. זהו פיילוט של מסלול הסליידרים הידני הרשמי. התאמת צירים לפי פרופיל מחבר ואופטימיזציית LoRAHub הן גרסאות נוספות במאמר. נשמרים כל תשעת הפלטים, גרסאות, תצורת הפקה, אורכי טוקנים ושיא זיכרון. פלט שמגיע לתקרת 1024 טוקנים מסומן כסיכון לחיתוך. תיקייה ללא `run_manifest.json` היא ריצה חלקית. [המאמר](https://aclanthology.org/2024.emnlp-main.241/).

## השוואה לאחר ההרצה

העבירי את `pilot-run` לריפו המקומי והריצי בסביבת ההערכה של Minimal, שבה כבר קיימים במטמון המודלים המקובעים MPNet, ‏MiniLM, ‏BERT NER ו־DeBERTa NLI. אפשר להכין עותק של הריצה לפני הערכה חוזרת באמצעות בחירת תיקיית פלט חדשה.

```powershell
python artifacts/experiments/styleremix_20261122/evaluate_pilot.py path/to/pilot-run path/to/pilot-evaluation
```

הסקריפט בודק את חתימות הפלט ואת התאמת המקורות לתשעת ה־Original. הוא מפעיל את סקר השימור הקפוא, מחשב שינוי ב־66 מאפייני סגנון ושינוי מהותי לפי הסף הקיים, ומשווה את זיהוי המחבר באמצעות אותו מבחן עזר שנבנה על 340 מקורות Train. טבלת ההשוואה הסופית תכלול גם שימור נרטיב פוליטי, לפי סקירה עיוורת של הטענה, הכיוון, המסגור והייחוס. קובץ `political_review_blind.csv` מערבב את שלוש זרועות השכתוב ומותיר את השיפוט למעריכים. מפרסמים גם את ספירת המקרים ששילבו מעבר סקר משמעות ושינוי סגנוני מהותי. אם פלט StyleRemix חופף למקור ייחוס מזוהה, החפיפה מדווחת לצד תוצאת זיהוי המחבר. הספים נשארים קבועים וההשוואה משתמשת ב־Train בלבד.

בבדיקה המקומית הייצוא הפיק בדיוק תשעה מקורות וההשוואה הקודמת שוחזרה ללא שינוי בקבצים. בדיקת ההרשאה נעצרה בהיעדר אסימון, ודוגמת ההפעלה נעצרה בהיעדר CUDA. טעינת המשקולות המלאות, יצירת הפלטים והערכתם עדיין ממתינות לסביבת GPU מורשית.
