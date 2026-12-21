# PLAN — SmartGoogleAssistant

תוכנית עבודה ומצב נוכחי (עודכן 21/12/2026).

## מטרות

1. **מיידי:** שעון בוקר חכם בעברית לילדים בבית (Lenovo Smart Clock דור 1, "Lenovo Color") — תחזית, המלצת לבוש, הומור, תזכורת יציאה.
2. **בינוני:** כאשר Google תאפשר Gemini for Home בישראל/עברית — לשדרג את השעון בצורה רשמית (דרך Google Home app).
3. **אופציונלי (דורש כבל):** להפוך את השעון ל-Home Assistant kiosk עם מיקרופון, מילת הפעלה ולוח בקרה בעברית (Kiosk Satellite + pipeline `עברית (Gemini)`).
4. **נלווה:** לשלוט ב-Fire TV Cube מתוך HA; לשמור על ניטור אוטומטי של זמינות Gemini.

## מה הושלם ✅

- [x] זיהוי השעון (`Lenovo Color`, 192.168.31.25) דרך Cast (8008) — `Lenovo Smart Clock` דור 1.
- [x] מחקר מצב Gemini for Home (28 מדינות, 13 שפות; ישראל/עברית לא; Assistant מסתיים 2.8.2027).
- [x] Home Assistant 2026.12.3 ב-Docker + Wyoming Whisper (he) + Wyoming Piper (he_IL).
- [x] אינטגרציית Google Generative AI (Gemini) — שיחה + STT + TTS (`he-IL`).
- [x] שני pipelines עבריים: `עברית (Gemini)` (מועדף) ו-`עברית (מקומי)`; נבדק round-trip.
- [x] זיהוי השעון ב-HA כ-`media_player.lenovo_color` (Cast) — השמעת TTS/מדיה.
- [x] Fire TV Cube ב-HA: `androidtv` (adbkey) → `media_player.fire_tv_192_168_31_31`, `remote.fire_tv_192_168_31_31`.
- [x] תחזית בוקר קולית: 07:30 ו-07:40, ראשון–שישי, דילוג חגים (Hebcal) + יום העצמאות.
- [x] צלצול עדין (gentle_chime.mp3) לפני כל הודעה; זרימה צלצול→דיבור ללא פער (פולינג במקום sleep).
- [x] קול נשי חם (sulafat) + סטייל "קצב דיבור מעט מהיר"; גיבוי Piper מקומי; עוצמה 0.8.
- [x] תוכן: ברכות מצחיקות (14), המלצת לבוש + "ותבדקו שוב שהתלבשתם...", חיזוק יומי (26), "בהצלחה" (10),
      תזכורת 07:40 עם "תוודאו שכולם התלבשו בהתאם למזג האוויר", "להתראות" (8), בדיחות בית-ספריות (20) — הכל בלשון רבים לילדים.
- [x] ניטור יומי של זמינות Gemini for Home (דף העזרה הרשמי) → ntfy (cron 09:07).
- [x] תיעוד בריפו (README.md, PLAN.md) ודחיפה ל-GitHub פרטי דרך SSH.

## מה הלאה / TODO

### שלב א — ניטור והמתנה ל-Gemini הרשמי (לא דורש כלום)
- [ ] להמתין להתראות ntfy מסקריפט הניטור.
- [ ] כשישראל/עברית יתווספו: לפתוח Google Home app → פרופיל → Home settings → "Set up Gemini for Home" → Get started
      (או `https://home.google.com/gemini`). לזכור: המעבר חד-כיווני לכל הבית.
- [ ] אם רוצים לבדוק ידנית: `python3 gemini-watch/watch_gemini_availability.py --force-check`.
- [ ] לנסות מהטלפון (סיכוי נמוך מישראל): בכרום → `googlehome://assistant/voice/setup` → אפשרות עם סמל הגלובוס.

### שלב ב — המרת השעון ל-kiosk (דורש כבל USB-A→USB-A ישר, זכר-זכר)
- [ ] לרכוש כבל USB-A→USB-A (straight-through, לא "bridge"/מותג עם צ'יפ), ומחשב עם ~20GB פנויים.
- [ ] כלי מומלץ: `TRusselo/lenovo-clock-ha-kiosk` (v0.1.x) — גיבוי מלא (BROM/mtkclient) → פתיחת bootloader → Magisk root →
      השבתת Google (Assistant/Cast/עדכונים) → Kiosk Satellite + לוח בקרה + Assist.
      ⚠️ כלי חדש ("vibecoded, unaudited"), עלול ללבנה את השעון; הגיבוי הוא דרך החזרה היחידה
      (`lck restore backup/clock.zip`, ~20 דק'). **אסור** factory reset מהשעון כשמחובר לרשת.
- [ ] ב-Kiosk Satellite: כתובת HA `http://192.168.31.144:8123`, משתמש `leoweins`, לבחור pipeline `עברית (Gemini)`.
- [ ] חלופות: `kortregt/lenovo-smart-clock-linux` (Alpine, stock נשאר ב-slot A; חזרה `fastboot set_active a`),
      `S7ruc7ureV01d/lenovo-smart-clock-lineage` (LineageOS 16, מאפשר APK-ים), `untocodes/lenovo-cube-hacking` (מחקרים).
- [ ] אחרי המרה: לוודא שהשעון עונה בעברית ("מה מזג האוויר?"), מילת הפעלה, ושה-cron של התחזית ממשיך לעבוד
      (הוא משמיע דרך `media_player.lenovo_color` — אם ה-Cast יושבת, нужно לעדכן את `MEDIA_PLAYER`/`HA` בסקריפט או להפעיל התראות דרך Kiosk Satellite).
- [ ] החזרה ל-stock בעתיד: `lck restore backup/clock.zip` (אותו כבל) — ואז השדרוג הרשמי ל-Gemini יופיע ב-Google Home.

### שלב ג — שיפורים אופציונליים
- [ ] אינטגרציית מזג אוויר ב-HA (Met.no) + קואורדינטות — ששאלות קוליות על מזג אוויר יענו גם ב-Assist.
- [ ] סקירה תקופתית של `morning_briefing.log` (למשל התראה ב-ntfy אם נכשלו 2 בקרים ברצף).
- [ ] n8n בקונטיינר נפרד (אם רוצים אוטומציות ויזואליות/חיבורים חיצוניים) — לא חובה.
- [ ] הרחבת תוכן: עוד ברכות/בדיחות/חיזוקים, אולי לפי עונות/חגים.
- [ ] שינוי סיסמת HA ושמירה מסודרת (או password manager) — כרגע ב-`CREDENTIALS.txt` (600).

## החלטות ופרמטרים (נכון להיום)

| נושא | ערך |
|---|---|
| מיקום | רחוב צוקרמן 21, תל אביב (`32.046683, 34.808592`) |
| לוח זמנים | ראשון–שישי 07:30 (morning) + 07:40 (leave) |
| עוצמה | 0.8 |
| קול | `sulafat` (נשי, Warm) + סטייל "חם, נעים, שמח, הומור, קצב מעט מהיר" |
| גיבוי TTS | `tts.piper` (`he_IL-saspeech-medium`) |
| צלצול | `/local/sounds/gentle_chime.mp3` (2.14 שנ') |
| דילוג חגים | yomtov לפי Hebcal + יום העצמאות |
| משך/קצב | `tts_get_url` מראש → play_media צלצול → פולינג סיום → play_media דיבור |
| ניטור Gemini | יומי 09:07 → ntfy topic `leon_opencode` |
| ריפו | `git@github.com:leoweins/SmartGoogleAssistant.git` (פרטי) |

## סיכונים / פתוחות

- **Gemini for Home בישראל/עברית** — לא הוכרז; תאריך לא ידוע. אם לא יגיע עד 2.8.2027, ה-Assistant על השעון עלול להפסיק לעבוד;
  במצב כזה המסלול היחיד לעברית הוא שלב ב (kiosk + HA).
- **המרת השעון** — סיכון Brick; דורשת כבל; כלי חדש ולא מנותח לעומק. לבצע רק אחרי קריאת README/all docs וגיבוי.
- **השמעה שנעצרת** — נצפה פעם אחת (3.7 שנ') ונעלם בהרצה חוזרת; אם חוזר — להפעיל לוג debug ל-Cast ולבדוק `idle_reason`.
- **מפתח Gemini** — המפתח הקיים עשוי להיגמר/להשתנות; במקרה כזה יש גיבוי Piper, אך שיחה חופשית תפסיק.
