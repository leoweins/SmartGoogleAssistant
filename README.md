# SmartGoogleAssistant (SmarGoogleAssistent)

מערכת ביתית שמטרתה להפוך את **Lenovo Smart Clock (דור 1, "Lenovo Color")** לשעון בוקר חכם בעברית,
לצד שכבת אוטומציה מבוססת Home Assistant — עד כמה שאפשר בלי פריצה, ועם מסלול מוכן מראש (Plan) להמרה מלאה בעתיד.

> נבנה בדצמבר 2026. כל הסודות (סיסמאות, טוקנים, מפתחות API, קונפיגורציית Home Assistant) **אינם** בריפו.

---

## 1. סקירה — מה יש כאן

| רכיב | תפקיד |
|---|---|
| **Home Assistant** (Docker, פורט 8123) | מרכז האוטומציה; שפת מערכת עברית, TZ Asia/Jerusalem, מדינה IL |
| **Wyoming Whisper** (מקומי) | STT עברי מקומי — `faster-whisper` מודל `small-int8`, שפה `he` |
| **Wyoming Piper** (מקומי) | TTS עברי מקומי — קול `he_IL-saspeech-medium` |
| **Google Generative AI** (Gemini API) | שיחה בעברית + STT/TTS בענן (`he-IL`), קול `sulafat` + סטייל |
| **Assist pipelines** | `עברית (Gemini)` (מועדף), `עברית (מקומי)`, ו-`Home Assistant` (ברירת מחדל, אנגלית) |
| **Lenovo Color** (Cast) | השעון מזוהה כ-`media_player.lenovo_color` — משמיע TTS/מדיה |
| **Fire TV Cube** (Android Debug Bridge) | `media_player.fire_tv_192_168_31_31` + `remote.fire_tv_192_168_31_31` |
| **morning_briefing.py** | תחזית בוקר קולית בעברית (07:30, 07:40, 07:50, ראשון–שישי, לא בחג) |
| **watch_gemini_availability.py** | ניטור יומי: מתי Gemini for Home יגיע לישראל/עברית → ntfy |
| **gentle_chime.mp3** | צלצול עדין (2.14 שנ') לפני כל הודעה |

---

## 2. הרכיבים בפירוט

### 2.1 Home Assistant — `homeassistant/compose.yaml`

- `ghcr.io/home-assistant/home-assistant:stable` (נבדק על 2026.12.3), `network_mode: host`, פורט 8123,
  TZ `Asia/Jerusalem`, volumes: `./config:/config`, `/etc/localtime`, `/run/dbus`.
- `rhasspy/wyoming-whisper:latest` — `--model small-int8 --language he --uri tcp://0.0.0.0:10300`,
  פורט מפורסם `127.0.0.1:10300`; volumes: `./whisper-data:/data`.
- `rhasspy/wyoming-piper:latest` — `--voice he_IL-saspeech-medium --uri tcp://0.0.0.0:10200`,
  פורט `127.0.0.1:10200`; volumes: `./piper-data:/data`.
- כתובת: `http://192.168.31.144:8123` (LAN) / `http://localhost:8123`.

### 2.2 הסקריפטים

| קובץ | מה עושה |
|---|---|
| `ha_onboard.py` | Onboarding חד-פעמי דרך REST: יצירת משתמש בעלים (`leoweins`, שפה `he`), השלמת שלבי onboarding, שמירת `CREDENTIALS.txt` (600), `.ha_token`. |
| `ha_auth.py` | התחברות מחדש עם הסיסמה דרך login flow (`handler: ["homeassistant", null]`) ושמירת `.ha_token` / `.ha_refresh_token`. |
| `ha_ws.py` | לקוח WebSocket מינימלי שמורץ **בתוך** קונטיינר Home Assistant (`docker exec -i ... python3 /tmp/ha_ws.py < cmds.json`) — משמש לשליפת states, הרצת flows וניהול pipelines. |
| `morning_briefing.py` | תחזית הבוקר הקולית (פירוט בהמשך). |
| `gemini-watch/watch_gemini_availability.py` | ניטור זמינות Gemini for Home (פירוט בהמשך). |
| `homeassistant/sounds/gentle_chime.mp3` | צלצול שנוצר סינתטית (ארפג'ו E5–G#5–B5 עם דעיכה, 2.14 שנ'), מוגש ב-`/local/sounds/gentle_chime.mp3` (מועתק ל-`/config/www/sounds/`). |
| `homeassistant/cron.example` | דוגמת שורות cron. |

### 2.3 אינטגרציות Home Assistant

- **Wyoming** ×2 (Whisper 10300, Piper 10200) — נוספו דרך config flow: `POST /api/config/config_entries/flow` עם `handler: "wyoming"`, `user_input: {host: "127.0.0.1", port: ...}`.
- **Google Generative AI** — נוסף עם `GEMINI_API_KEY` (מפתח עובד; ראו "תובנות"), ברירת מחדל:
  chat `models/gemini-3.1-flash-lite`, TTS `models/gemini-3.8-flash-tts`. נותן:
  `conversation.google_ai_conversation`, `stt.google_ai_stt`, `tts.google_ai_tts`.
- **Cast** — זיהה אוטומטית: `media_player.lenovo_color`, `media_player.sofcast`, `media_player.aftr_31_cast`.
- **Android Debug Bridge** (`androidtv`) — Fire TV Cube: `host: 192.168.31.31`, `port: 5555`,
  `device_class: firetv`, `more_options: {adbkey: "/config/.android/adbkey"}` (הועתק מ-`~/.android/adbkey`
  שכבר מאושר על ה-Cube). יצר `media_player.fire_tv_192_168_31_31` + `remote.fire_tv_192_168_31_31`.
- **Google Translate TTS** (ברירת מחדל של HA), **Sun**, **Backup**, **go2rtc**, **Cast**, **Radio Browser** ועוד — ברירת מחדל של HA.

### 2.4 Assist pipelines (WS: `assist_pipeline/pipeline/*`)

| שם | STT | Conversation | TTS | הערות |
|---|---|---|---|---|
| `עברית (Gemini)` — **מועדף** | `stt.google_ai_stt` (`he-IL`) | `conversation.google_ai_conversation` (`he`) | `tts.google_ai_tts` (`he-IL`) | prefer_local_intents=true |
| `עברית (מקומי)` | `stt.faster_whisper` (`he`) | `conversation.google_ai_conversation` (`he`) | `tts.piper` (`he_IL`, `he_IL-saspeech-medium`) | גיבוי פרטי/אופליין |
| `Home Assistant` | — | `conversation.home_assistant` (`en`) | — | ברירת מחדל מקורית |

בדיקה: `POST /api/tts_get_url` + `play_media` על `media_player.lenovo_color`;
או pipeline מלא ב-WS `assist_pipeline/run` עם אודיו PCM 16k חד-ערוצי (עובד: תמלול מדויק ~2 שנ', תשובת Gemini בעברית ~2 שנ').

### 2.5 תחזית הבוקר — `morning_briefing.py`

- **לוח זמנים** (cron, TZ Asia/Jerusalem, ראשון–שישי `0-5`):
  - `30 7` → `--part morning`: צלצול → "בוקר טוב ילדים חמודים!" + ברכה מצחיקה (מאגר 14) + יום בשבוע + תאריך בעברית + מזג אוויר + המלצת לבוש + "ותבדקו שוב שהתלבשתם מתאים למזג האוויר." + חיזוק יומי מצחיק (26) + "בהצלחה" (10 וריאציות).
  - `40 7` → `--part leave`: צלצול → "שבע ארבעים! צריך לצאת מהבית. תוודאו שכולם התלבשו בהתאם למזג האוויר." + משפט מצחיק (19) + "להתראות" מצחיק (8) + בדיחה בית-ספרית (20, למשל "השומר כבר סוגר את השער", "המנהל כבר חזר הביתה", "הג'וקים בכיתה מתגעגעים").
  - `50 7` → `--part late`: צלצול → "שבע חמישים! אתם ממש מאחרים." + משפט מצחיק (16, למשל "אם לא תצאו עכשיו, המנהלת תתעצבן", "החתולים יכנסו בלעדיכם", "השומר יסגור את השער וילך להפסקת קפה").
- **חגים**: מדלג על ימים שה-Hebcal מסמן `yomtov: true` ועל יום העצמאות (`יום העצמאות` / `Yom HaAtzma'ut`). שבת ממילא לא נכללת (ה-cron לא רץ).
- **מזג אוויר**: Open-Meteo (בלי מפתח) לקואורדינטות של רחוב צוקרמן 21, תל אביב — `32.046683, 34.808592`,
  `timezone=Asia/Jerusalem`, current + daily (weather_code, tmax, tmin, precip prob, wind).
- **המלצת לבוש**: לפי טמפרטורה (מעיל חורף ≤10°, מעיל חם ≤15°, ג'קט/סוודר ≤19°, קל-בינוני ≤23°, קל ≤27°, חם מעל), עם תוספות: שכבה בבוקר קריר, מטרייה אם סיכוי גשם ≥30%, רוח ≥35 קמ"ש, מים בחום ≥30°.
- **השמעה**: `tts_get_url` (יצירה מראש, קול `sulafat` + סטייל: "קול נשי חם, נעים, שמח וחייכני, עם קורטוב הומור, וקצב דיבור מעט מהיר") → `volume_set 0.8` → `play_media` צלצול → המתנה בפולינג עד סוף הצלצול → `play_media` קובץ הדיבור. גיבוי: `tts.piper` (`he_IL-saspeech-medium`).
- **ארגומנטים**: `--dry-run`, `--date YYYY-MM-DD`, `--force`, `--no-chime`, `--volume`, `--part morning|leave|late`.
- **קבצים**: `.long_lived_token` (JWT לשנה), לוג `morning_briefing.log`.
- **בדיקה שקטה**: `python3 morning_briefing.py --part leave --volume 0` (מכוון ל-0.8 בסוף — להחזיר אחר כך).

### 2.6 ניטור Gemini for Home — `gemini-watch/`

- `watch_gemini_availability.py` שולף את דף העזרה הרשמי
  `https://support.google.com/googlehome/answer/16618650?hl=en`, ממצא את טבלת
  "Countries & languages with early access", בודק אם `Israel` או `Hebrew` מופיעים.
- כשישראל/עברית מופיעים לראשונה — שולח ntfy (קונפיגורציה ב-`~/.config/takeout-pipeline/ntfy.env`,
  משתנים `NTFY_URL`/`NTFY_TOPIC`/`NTFY_SERVER`/`NTFY_TOKEN`; **לא** בריפו).
- מצב ב-`state.json`, לוג ב-`watch.log`; cron יומי 09:07. `--test-ntfy`, `--force-check`.

---

## 3. ציר זמן — מה נעשה (20–21/12/2026)

1. זיהוי השעון ברשת דרך Cast (פורט 8008): `friendlyName: Lenovo Color`, `modelName: Lenovo Smart Clock`,
   `friendly name` של Lenovo Smart Clock דור 1 (`CD-24501F`, MT8167S, Android Things 8.1), Cast 1.56.285116,
   locale en-US, country IL, TZ Asia/Jerusalem.
2. מחקר: Gemini for Home — Early access ב-28 מדינות ו-13 שפות; ישראל ועברית לא כלולות; Google Assistant יופסק ב-2.8.2027;
   מכשירי צד-שלישי (כולל Lenovo Smart Clock) אמורים להתאים; אין דרך/קושחה להפעיל Gemini for Home ידנית.
   בנוסף נבדקו פרויקטי המרה קהילתיים (TRusselo/lenovo-clock-ha-kiosk, kortregt Alpine, LineageOS 16, luna-clockd וכו').
3. הקמת HA ב-Docker (compose), onboarding, אינטגרציות Wyoming, מפתח Gemini, pipelines, בדיקות round-trip.
4. הוספת Fire TV Cube (`androidtv` + adbkey) — עובד; זוהו גם `media_player.sofcast` ו-`media_player.aftr_31_cast`.
5. תחזית הבוקר: גרסה ראשונה (טקסט בסיסי, TTS ברירת מחדל), ואז שיפורים: צלצול, קול נשי + סטייל, תוכן עשיר,
   תזכורת 07:40 נפרדת, לשון רבים לילדים, בדיחות בית-ספריות, עוצמה 0.8, זרימת צלצול→דיבור ללא פער.
6. ניטור ntfy יומי + cron.
7. איסוף הריפו הזה.

---

## 4. תובנות, בעיות ופתרונות (Gotchas)

### Gemini / Google
- **Gemini for Home אינו קושחה ואינו APK** — זה opt-in בשרתי גוגל ברמת חשבון/בית (Google Home app → Home settings → "Set up Gemini for Home" / `home.google.com/gemini`).
  במכשיר צד-שלישי זה נפתח רק כשה-home זכאי (מדינה + שפה נתמכות). ישראל ועברית לא נתמכות נכון ל-12/2026.
  בדיקה: `home.google.com/gemini` החזיר "אין מכשיר תואם".
- מפתח API: המפתח מ-`~/.podcast.env` הוחזר 402 "prepayment credits are depleted";
  המפתח מ-`~/.config/dub-studio/config.env` עובד.
- מודלים: `gemini-2.5-flash` / `gemini-2.0-flash` / `gemini-2.5-flash-lite` החזירו 404 ("no longer available to new users");
  עבדו: `gemini-flash-latest`, `gemini-flash-lite-latest`, `gemini-3.1-flash-lite` (ברירת מחדל ב-HA), `gemini-3.8-flash-tts`.
- TTS של Gemini: `voice` = voice_id באותיות קטנות (`sulafat`, `aoede`, `leda`, `despina`, `vindemiatrix`, `achernar`...);
  `style` (טקסט חופשי) נתמך רק במודלים >= 3.8; עובד גם בעברית. `tts_get_url` מחזיר URL ל-`/api/tts_proxy/...mp3`
  עם תצוגת אורך (~14 שנ' להודעה של ~300 תווים).

### Home Assistant 2026.12
- Onboarding: `POST /api/onboarding/users` (client_id, name, username, password, language) → `auth_code` →
  `POST /auth/token` (grant_type=authorization_code). שלבי `core_config`/`analytics`/`integration` דורשים Bearer token.
- Login flow חדש: `POST /auth/login_flow` דורש `handler` כ**רשימה בת 2** (`["homeassistant", null]`), לא מחרוזת.
- token גישה תקף 1800 שנ'; טוקן ארוך-טווח נוצר ב-WS: `{"type":"auth/long_lived_access_token","client_name":"...","lifespan":365}`.
- עדכון core config: WS `config/core/update` (ל-REST `/api/config/core/update` יש 404).
- WebSocket: `assist_pipeline/run` — הודעות בינאריות מקבלות **בית handler_id (1-based) בתחילתן**; סוף זרם = הודעת בית handler_id בלבד.
- פקודות `assist_pipeline/pipeline/list|create|update|set_preferred` הן פקודות storage-collection.
- דף `/local` (→ `/config/www`) נרשם רק אם התיקייה קיימת **בעת עליית HA**; אם יצרתם אחר כך — הפעילו מחדש את HA.
- Cast media player: במצב `off` `state_attributes` ריקים (אין `volume_level` בתצוגה) — אבל `volume_set` עובד.
  מדיה מושמעת ב-`play_media` עם `media_content_type: music`; בקשת `play_media` עשויה לקחת ~2 שנ'.
- אמינות: ב-08:03 ההשמעה נעצרה אחרי 3.7 שנ' (השעון עבר ל-`off`), בהרצה חוזרת נוגן עד הסוף (12.7 שנ') —
  כנראה קפיצת Wi-Fi או הפרעה במכשיר. לכן: המתנה בפולינג במקום `sleep` קבוע, ולוג מלא (`morning_briefing.log`).
- `tts.speak` עובד (מחזיר 200) אבל חוסם על יצירת האודיו → עדיף `tts_get_url` מראש ואז `play_media` (צלצול→דיבור רציף).

### שמע מקומי מול ענן
- Whisper מקומי (`small-int8`) מול 4 ליבות ועומס CPU כבד (takeout pipeline ~140%): 15–17 שנ' לתמלול קצר.
  Google AI STT (`he-IL`): ~2 שנ' ותמלול מדויק יותר.
- Piper עברי: קול יחיד `he_IL-saspeech-medium`; עובד מקומית ללא מפתח.

### עברית / עיצוב הטקסט
- מספרים: נקבה למעלות/שנים ("חמש", "עשרים ואחת", "אלפים עשרים ושש"), זכר לתאריכים ("בעשרים ואחד בדצמבר"); הטיית חודשים עם ב' ("בדצמבר", "בינואר").
- Hebcal API: פרמטרים `start`/`end`; שדה `yomtov: true` לימי חג; יום העצמאות אינו yomtov (מזוהה לפי `hebrew: יום העצמאות`).
- כל הפניות בהודעות מופנות לילדים בלשון רבים.

### Fire TV / Cast
- Fire TV Cube: אינטגרציית `androidtv` ("Android Debug Bridge"); ה-Fire TV מופיע כ-`fire_tv` (virtual integration supported_by androidtv).
  דרוש `adbkey` מוסמך — הועתק מ-`~/.android/adbkey` (כבר מאושר על ה-Cube) ל-`/config/.android/adbkey`.
- `media_player.sofcast` (אפליקציית SofCast של Fire TV) ו-`media_player.aftr_31_cast` זוהו גם דרך Cast.

### ntfy
- `monitor_status.py` / הסקריפטים קוראים `~/.config/takeout-pipeline/ntfy.env` (`NTFY_URL`), לא מודפסים ללוג.

### n8n
- לא מותקן. n8n = פלטפורמת אוטומציה גרפית (Node.js, Docker) עם מאות אינטגרציות וצמתי קוד; מקושרת ל-HA דרך Webhooks או API של HA. אפשר להעביר אליה את התחזית בעתיד (לא נדרש).

---

## 5. מבנה הריפו

```
README.md
PLAN.md
.gitignore
homeassistant/
  compose.yaml          # HA + wyoming-whisper + wyoming-piper
  ha_onboard.py         # onboarding חד-פעמי (REST)
  ha_auth.py            # התחברות מחדש -> .ha_token / .ha_refresh_token
  ha_ws.py              # WS client (רץ בתוך קונטיינר HA)
  morning_briefing.py   # תחזית בוקר קולית (07:30 + 07:40)
  sounds/gentle_chime.mp3
  cron.example
gemini-watch/
  watch_gemini_availability.py
  README.md
```

---

## 6. התקנה מחדש (מקוצר)

1. `docker compose up -d` בתיקיית `homeassistant/`.
2. `python3 ha_onboard.py` (יוצר משתמש בעלים Hebrew + CREDENTIALS.txt + .ha_token).
3. הוספת אינטגרציות דרך UI/flow: Wyoming ×2 (127.0.0.1:10300, 127.0.0.1:10200), Google Generative AI (מפתח API), Android Debug Bridge ל-Fire TV.
4. יצירת pipelines (או דרך UI: Settings → Voice assistants → Add assistant).
5. העתקת `sounds/gentle_chime.mp3` ל-`config/www/sounds/` והפעלה מחדש של HA.
6. יצירת טוקן ארוך-טווח (WS `auth/long_lived_access_token`) ושמירה ב-`.long_lived_token` (600).
7. שורות cron לפי `cron.example` (TZ Asia/Jerusalem).

---

## 7. אבטחה

- סודות מקומיים (לא בריפו): `CREDENTIALS.txt`, `.ha_token`, `.ha_refresh_token`, `.long_lived_token`,
  `config/.storage/*`, מפתח Gemini (`~/.config/dub-studio/config.env`), `ntfy.env`.
- `.gitignore` מונע דחיפתם. אין להעלותם ל-GitHub.
