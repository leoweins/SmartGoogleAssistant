#!/usr/bin/env python3
"""Morning weather briefing spoken on the Lenovo Smart Clock (via Home Assistant).

Schedule (cron, Asia/Jerusalem, Sunday–Friday):
  07:30  --part morning   chime + greeting/date/weather/clothing + funny daily encouragement
  07:40  --part leave     chime + "time to leave" reminder + funny line
Skips Jewish holidays (yomtov per Hebcal) and Yom HaAtzmaut.

Location: Zuckerman 21, Tel Aviv (32.046683, 34.808592). Weather: Open-Meteo.
TTS: Google AI TTS (Gemini) Hebrew, warm female voice (sulafat) + style; falls back to local Piper.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
HA = "http://localhost:8123"
HA_LAN = "http://192.168.31.144:8123"
TOKEN_FILE = HERE / ".long_lived_token"
LOG = HERE / "morning_briefing.log"

TZ = ZoneInfo("Asia/Jerusalem")
LAT, LON = 32.046683, 34.808592
PLACE = "תל אביב"
MEDIA_PLAYER = "media_player.lenovo_color"
VOLUME = 0.8

CHIME_URL = f"{HA_LAN}/local/sounds/gentle_chime.mp3"
CHIME_WAIT_SEC = 2.35

TTS_PRIMARY = (
    "tts.google_ai_tts",
    "he-IL",
    {
        "voice": "sulafat",
        "style": "קול נשי חם, נעים, שמח וחייכני, עם קורטוב הומור, וקצב דיבור מעט מהיר",
    },
)
TTS_FALLBACK = ("tts.piper", "he_IL", {"voice": "he_IL-saspeech-medium"})
UA = "Mozilla/5.0 (X11; Linux x86_64) morning-briefing/2.0"


def log(msg: str) -> None:
    ts = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"[{ts}] {msg}\n")


def http_get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def ha_post(token: str, path: str, payload: dict, timeout: int = 120):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(HA + path, data=data, method="POST")
    req.add_header("Content-Type", "application/json; charset=utf-8")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "ignore")[:3000]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore")[:300]
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}"


# ---------- Hebrew numbers (feminine — degrees / years; masculine — dates) ----------
_ONES_F = ["אפס", "אחת", "שתיים", "שלוש", "ארבע", "חמש", "שש", "שבע", "שמונה", "תשע", "עשר"]
_TEENS_F = {
    11: "אחת עשרה", 12: "שתים עשרה", 13: "שלוש עשרה", 14: "ארבע עשרה", 15: "חמש עשרה",
    16: "שש עשרה", 17: "שבע עשרה", 18: "שמונה עשרה", 19: "תשע עשרה",
}
_TENS = {20: "עשרים", 30: "שלושים", 40: "ארבעים", 50: "חמישים", 60: "שישים", 70: "שבעים", 80: "שמונים", 90: "תשעים"}


def he_num(n: int) -> str:
    """Feminine cardinal for 0..99 (degrees, years)."""
    n = int(round(n))
    neg = n < 0
    n = abs(n)
    if n <= 10:
        s = _ONES_F[n]
    elif n < 20:
        s = _TEENS_F[n]
    elif n < 100:
        tens, ones = divmod(n, 10)
        s = _TENS[tens * 10] + ((" ו" + _ONES_F[ones]) if ones else "")
    else:
        s = str(n)
    return ("מינוס " + s) if neg else s


_DAYS_M = {
    1: "אחד", 2: "שניים", 3: "שלושה", 4: "ארבעה", 5: "חמישה", 6: "שישה", 7: "שבעה", 8: "שמונה",
    9: "תשעה", 10: "עשרה", 11: "אחד עשר", 12: "שנים עשר", 13: "שלושה עשר", 14: "ארבעה עשר",
    15: "חמישה עשר", 16: "שישה עשר", 17: "שבעה עשר", 18: "שמונה עשר", 19: "תשעה עשר",
    20: "עשרים", 21: "עשרים ואחד", 22: "עשרים ושניים", 23: "עשרים ושלושה", 24: "עשרים וארבעה",
    25: "עשרים וחמישה", 26: "עשרים ושישה", 27: "עשרים ושבעה", 28: "עשרים ושמונה", 29: "עשרים ותשעה",
    30: "שלושים", 31: "שלושים ואחד",
}
_MONTHS_B = {
    1: "בינואר", 2: "בפברואר", 3: "במרץ", 4: "באפריל", 5: "במאי", 6: "ביוני",
    7: "ביולי", 8: "באוגוסט", 9: "בספטמבר", 10: "באוקטובר", 11: "בנובמבר", 12: "בדצמבר",
}
_WEEKDAY = {0: "שני", 1: "שלישי", 2: "רביעי", 3: "חמישי", 4: "שישי", 5: "שבת", 6: "ראשון"}
_DAY_F = ["אפס", "אחד", "שתיים", "שלוש", "ארבע", "חמש", "שש", "שבע", "שמונה", "תשע", "עשר"]


def he_date(day: dt.date) -> str:
    """e.g. 'בעשרים ואחד בדצמבר, אלפים עשרים ושש'"""
    d = day.day
    date_part = f"ב{_DAYS_M[d]} {_MONTHS_B[day.month]}"
    y = day.year
    if y >= 2000:
        rest = y - 2000
        year_part = "אלפיים" if rest == 0 else "אלפים " + he_num(rest)
    else:
        year_part = str(y)
    return f"{date_part}, {year_part}"


# ---------- WMO weather codes ----------
_WMO = {
    0: "בהיר", 1: "בהיר עד מעונן חלקית", 2: "מעונן חלקית", 3: "מעונן",
    45: "ערפל", 48: "ערפל קפוא", 51: "טפטוף קל", 53: "טפטוף", 55: "טפטוף כבד",
    56: "טפטוף קפוא", 57: "טפטוף קפוא כבד", 61: "גשם קל", 63: "גשם", 65: "גשם כבד",
    66: "גשם קפוא", 67: "גשם קפוא כבד", 71: "שלג קל", 73: "שלג", 75: "שלג כבד",
    77: "גרגרי שלג", 80: "ממטרים קלים", 81: "ממטרים", 82: "ממטרי עז", 85: "ממטרי שלג",
    86: "ממטרי שלג כבדים", 95: "סופת רעמים", 96: "סופת רעמים עם ברד", 99: "סופת רעמים עזה עם ברד",
}


def weather_desc(code) -> str:
    try:
        return _WMO.get(int(code), "מעונן")
    except Exception:
        return "מעונן"


# ---------- Holiday (Hebcal) ----------
def holiday_for(day: dt.date) -> str | None:
    """Return the holiday name if `day` is a day off (yomtov or Yom HaAtzmaut), else None."""
    d = day.isoformat()
    url = f"https://www.hebcal.com/hebcal?v=1&cfg=json&start={d}&end={d}&i=on&maj=on&mod=on&min=off"
    data = http_get_json(url)
    for it in data.get("items", []):
        if it.get("category") != "holiday":
            continue
        title = it.get("title") or ""
        hebrew = it.get("hebrew") or ""
        if it.get("yomtov") or "HaAtzma" in title or "העצמאות" in hebrew:
            return hebrew or title
    return None


# ---------- Weather (Open-Meteo) ----------
def get_weather(day: dt.date) -> dict:
    params = {
        "latitude": LAT, "longitude": LON, "timezone": "Asia/Jerusalem",
        "current": "temperature_2m,apparent_temperature,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max",
    }
    if day == dt.datetime.now(TZ).date():
        params["forecast_days"] = 1
    else:
        params["start_date"] = day.isoformat()
        params["end_date"] = day.isoformat()
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    d = http_get_json(url)
    cur = d.get("current", {})
    daily = d.get("daily", {})
    return {
        "cur": float(cur.get("temperature_2m")),
        "feels": float(cur.get("apparent_temperature", cur.get("temperature_2m"))),
        "cur_code": cur.get("weather_code"),
        "code": (daily.get("weather_code") or [None])[0],
        "tmax": float((daily.get("temperature_2m_max") or [0])[0]),
        "tmin": float((daily.get("temperature_2m_min") or [0])[0]),
        "rain": float((daily.get("precipitation_probability_max") or [0])[0] or 0),
        "wind": float((daily.get("wind_speed_10m_max") or [0])[0] or 0),
    }


def clothing_advice(w: dict) -> str:
    tmax, tmin, rain, wind = w["tmax"], w["tmin"], w["rain"], w["wind"]
    if tmax <= 10:
        s = "מומלץ להתלבש חם מאוד: מעיל חורף, שכבות וצעיף."
    elif tmax <= 15:
        s = "מומלץ מעיל חם ושכבות."
    elif tmax <= 19:
        s = "מומלץ ג'קט או סוודר חם."
    elif tmax <= 23:
        s = "מומלץ בגדים קלים עד בינוניים, ואולי שכבה דקה."
    elif tmax <= 27:
        s = "מומלץ בגדים קלים."
    else:
        s = "מומלץ להתלבש קל, יהיה חם."
    if tmin <= 12 and tmax - tmin >= 8 and tmax > 15:
        s += " בבוקר עוד קריר, אז כדאי שכבה נוספת."
    if rain >= 30:
        s += " כדאי לקחת מטרייה, יש סיכוי לגשם."
    if wind >= 35:
        s += " צפויה רוח חזקה."
    if tmax >= 30:
        s += " יהיה חם מאוד, הקפידו לשתות מים."
    return s


# ---------- Pools ----------
ENCOURAGEMENTS = [
    "חיזוק יומי: גם אם הבוקר התחיל עם גרביים לא תואמות, אתם עדיין אלופים.",
    "חיזוק יומי: אין דבר כזה יום רע, יש רק יום שעוד לא קיבל קפה.",
    "חיזוק יומי: גם הסנדוויץ' הכי פשוט יכול להיות ארוחת גורמה. הכל תלוי בגישה.",
    "חיזוק יומי: אתם לא צריכים להיות מושלמים היום. מספיק להיות עצמכם, וזה כבר הישג מרשים.",
    "חיזוק יומי: היום זה יום מצוין לעשות משהו קטן ומשמח. אפילו למצוא את הגרב התואמת.",
    "חיזוק יומי: אל תפחדו מהמשימות של היום. הן מפחדות מכם.",
    "חיזוק יומי: הצלחה זה לא לא ליפול. הצלחה זה ליפול ולקום עם חיוך ועם שיער מסודר.",
    "חיזוק יומי: תאמינו בעצמכם. גם המחשב לפעמים צריך הפעלה מחדש, וזה בסדר גמור.",
    "חיזוק יומי: יום חדש, הזדמנויות חדשות, וכוס קפה חדשה. סדר העדיפויות נכון.",
    "חיזוק יומי: אם משהו לא מסתדר היום, נסו לסובב אותו. אם גם זה לא עוזר, תסובבו את עצמכם ותחייכו.",
    "חיזוק יומי: אתם חזקים יותר ממה שאתם חושבים, ואולי גם יותר ממה שהשעון המעורר חושב.",
    "חיזוק יומי: היום יהיה יום טוב. ואם לא, לפחות יהיו בו רגעים טובים, וזה גם משהו.",
    "חיזוק יומי: גם הענקים התחילו בתור ילדים עם גרביים לא תואמות.",
    "חיזוק יומי: חיוך אחד בבוקר שווה אלף מילים. וזה גם חוסך במילים.",
    "חיזוק יומי: מי שלא מנסים לא טועים. מי שכן מנסים אולי יטעו, אבל לפחות יהיה להם סיפור טוב.",
    "חיזוק יומי: היום הוא יום מצוין להיות גרסה משופרת של עצמכם. או לפחות גרסה ערה.",
    "חיזוק יומי: אל תתנו לפקקים או לתורים לשבש את היום. הם סתם מנסים לגנוב לכם את הבוקר.",
    "חיזוק יומי: יש לכם את זה! ואם אין, תמצאו את זה איפשהו בין הכיסים.",
    "חיזוק יומי: לנשום עמוק, לחייך, ולשתות מים. קפה זה גם מים, בערך.",
    "חיזוק יומי: היום תעשו משהו טוב אחד. אפילו רק להגיד למישהו בוקר טוב.",
    "חיזוק יומי: אם החיים נותנים לכם לימונים, תעשו לימונדה. ואם אין סוכר, תשתו עם חיוך.",
    "חיזוק יומי: בוקר טוב לכם, אלופי הבית, ולמי ששולט בשלט של המזגן.",
    "חיזוק יומי: כל מומחה היה פעם מתחיל, וכל בוקר הוא התחלה חדשה.",
    "חיזוק יומי: העולם אולי לא ישתנה היום, אבל אתם בהחלט יכולים. גם זה משהו.",
    "חיזוק יומי: אם אתם מרגישים קטנים היום, תזכרו שאתם גדולים יותר מהפירור של הלחם על הרצפה.",
    "חיזוק יומי: היום זה יום טוב לחייך למישהו. גם אם זה רק לעצמכם במראה.",
]

LEAVE_LINES = [
    "זריז! המפתחות לא יקפצו לכיס מעצמם.",
    "תזכורת: הנעליים לא ינעלו את עצמן, למרות כל הטכנולוגיה של היום.",
    "קדימה! אם תצאו עכשיו, יש סיכוי טוב שאפילו תגיעו בזמן.",
    "אל תשכחו את הארנק. הוא לא אוהב להישאר לבד בבית.",
    "אם תשכחו את המפתחות, תזכו לחזור הביתה ולעשות קרדיו חינם. עדיף לא לנסות.",
    "קומו והתקדמו! הספה תחכה לכם בסבלנות עד הערב.",
    "יציאה בזמן היא סוג של קסם. נסו את הכישוף הזה היום.",
    "לצאת עכשיו זה כמו להגיד בוקר טוב לעולם. פשוט תעשו את זה.",
    "אל תשכחו את הטלפון! הוא הרגע הרגיש שהוא מקבל הודעה חשובה.",
    "זכרו: העולם לא מחכה, אבל הוא בהחלט מבין אם תאחרו בשתי דקות.",
    "קדימה, צעד ראשון עם הרגל הימנית, צעד שני עם השמאלית, ואת השאר כבר תמצאו בדרך.",
    "השעון אומר שבע ארבעים, והשעון לא טועה. בדרך כלל.",
    "המפתחות, הארנק, הראש. שלושת הדברים האלה איתכם? יאללה, לדרך!",
    "היום יום חדש, ואתם עוד לא איחרנו! זה הישג נהדר.",
    "צאו מהבית כמו מנצחים: עם חיוך, עם תיק, ועם נשימה עמוקה.",
    "קדימה! המטרייה, אם צריך, כבר מחכה ליד הדלת.",
    "אם אתם מחפשים תירוץ להישאר בבית, הוא כנראה לא ימצא חן בעיני מי שמחכה לכם.",
    "השיעור הראשון מחכה לכם. או שזאת הסיבה לצאת, או שזאת הסיבה להישאר.",
    "עוד רגע יוצאים! ותזכרו: גם מי שמאחרים, לפחות עושים את זה בסטייל.",
]


GREETINGS = [
    "בוקר טוב ילדים חמודים! השמש קמה, והשמיכה מבקשת להיפרד לשלום.",
    "בוקר טוב ילדים חמודים! הגיע הזמן לקום — המיטה כבר מקנאה בכם שאתם הולכים לבית הספר.",
    "בוקר טוב ילדים חמודים! קמים עם חיוך, גם אם החיוך עוד חצי ישן.",
    "בוקר טוב ילדים חמודים! היום מתחיל ברגל ימין, או בשתי רגליים אם אתם מתעקשים.",
    "בוקר טוב ילדים חמודים! מי שעוד לא קמו מפסידים את החלק הכי טוב של הבוקר: הקפה של אמא ואבא.",
    "בוקר טוב ילדים חמודים! ציפורים מצייצות, השעון מצלצל, והכריך כבר מחכה בתיק.",
    "בוקר טוב ילדים חמודים! בוקר חדש, המון אנרגיה, ומקלחת אחת שתעשה פלאים.",
    "בוקר טוב ילדים חמודים! היום הולך להיות יום מוצלח — אני מרגישה את זה באוויר, או שזה הריח של הלחם.",
    "בוקר טוב ילדים חמודים! אם אתם עוד עייפים, תזכרו שגם הקפה צריך חמש דקות להתעורר.",
    "בוקר טוב ילדים חמודים! יום חדש, הרפתקה חדשה, ואולי גם גרביים תואמות.",
    "בוקר טוב ילדים חמודים! אתמול נגמר, היום התחיל, וזה הזמן להיות אלופים.",
    "בוקר טוב ילדים חמודים! מתחילים את היום ברגל ימין, עם חיוך ועם קצת חלב בדגנים.",
    "בוקר טוב ילדים חמודים! העולם מחכה לכם, וגם ההסעה.",
    "בוקר טוב ילדים חמודים! השעון אמר לקום, ואני אומרת: קומו עם חיוך!",
]

SEND_OFFS = [
    "בהצלחה, עלו והצליחו!",
    "בהצלחה! שתצליחו כמו רכבת שיוצאת בזמן.",
    "בהצלחה! לכו בכיף, תלמדו הרבה, ותחזרו עם חיוך.",
    "בהצלחה! עלו על הדרך ועשו חיים.",
    "בהצלחה! היום שלכם מתחיל עכשיו, תעשו ממנו משהו גדול.",
    "בהצלחה! תהיו אלופים, גם אם הגרביים לא תואמות.",
    "בהצלחה! ילדים חמודים, העולם מחכה לכם.",
    "בהצלחה! סעו, עלו והצליחו, כמו רכבת שלא עוצרת.",
    "בהצלחה! שיהיה לכם אומץ לחלום, וכריך טוב בתיק.",
    "בהצלחה! המפתח להצלחה הוא להתחיל, ואתם כבר בדרך.",
]

LEAVE_BYES = [
    "להתראות, רכבת ההצלחה יוצאת לדרך!",
    "להתראות! שיהיה יום מוצלח, ואל תשכחו לחייך.",
    "להתראות, אלופים! העיר מחכה לכם.",
    "להתראות! תלכו בשמחה, תעשו חיים.",
    "להתראות! יום נהדר מחכה לכם בחוץ.",
    "להתראות! ותזכורת קטנה: מי שלא לקחו ארנק, רצים חזרה!",
    "להתראות! הכי חשוב: תיהנו, תלמדו, ותחזרו בשלום.",
    "להתראות, ילדים חמודים! העולם הוא שלכם היום.",
]


def morning_message(day: dt.date, w: dict) -> str:
    o = day.toordinal()
    idx = o % len(ENCOURAGEMENTS)
    weekday = _WEEKDAY[day.weekday()]
    parts = [
        GREETINGS[o % len(GREETINGS)],
        f"היום יום {weekday} בשבוע, {he_date(day)}.",
        f"מזג האוויר הצפוי היום ב{PLACE}: {weather_desc(w['code'])}.",
        f"הטמפרטורות בין {he_num(w['tmin'])} ל{he_num(w['tmax'])} מעלות, ועכשיו {he_num(w['cur'])} מעלות.",
        clothing_advice(w),
        "ותבדקו שוב שהתלבשתם מתאים למזג האוויר.",
        ENCOURAGEMENTS[idx],
        SEND_OFFS[o % len(SEND_OFFS)],
    ]
    return " ".join(parts)


LEAVE_AFTER = [
    "השומר כבר סוגר את השער.",
    "המנהל כבר חזר הביתה.",
    "הג'וקים בכיתה מתגעגעים.",
    "המורה כבר יוצאת מדעתה.",
    "המורה כבר ספרה עד עשר ומתחילה שוב.",
    "הפעמון כבר מחכה לצלצל.",
    "הלוח כבר מחכה לגיר הראשון של היום.",
    "המורה כבר כתבה את התאריך על הלוח.",
    "הכיתה כבר מחכה, ורק אתם חסרים.",
    "התור בכניסה כבר מתקצר.",
    "החברים כבר שואלים איפה אתם.",
    "המנהלת כבר עומדת בחצר.",
    "הצלצול הראשון כבר בדרך.",
    "המורה כבר מסתכלת על השעון כל שתי שניות.",
    "החדרן כבר סידר את הכיסאות.",
    "המזכירה כבר מחפשת את השם שלכם ברשימה.",
    "המורה כבר מחכה ליד הלוח עם גיר טרי.",
    "השומר כבר מסתכל על השעון.",
    "הכיתה כבר שקטה, וזה כבר חשוד.",
    "השיעור הראשון עוד לא התחיל, אבל הוא כבר מחכה.",
]


def leave_message(day: dt.date) -> str:
    o = day.toordinal()
    return (
        f"שבע ארבעים! צריך לצאת מהבית. תוודאו שכולם התלבשו בהתאם למזג האוויר. "
        f"{LEAVE_LINES[o % len(LEAVE_LINES)]} "
        f"{LEAVE_BYES[o % len(LEAVE_BYES)]} {LEAVE_AFTER[o % len(LEAVE_AFTER)]}"
    )


LATE_LINES = [
    "אם לא תצאו עכשיו, המנהלת תתעצבן.",
    "אם לא תצאו עכשיו, החתולים יכנסו בלעדיכם.",
    "אם לא תצאו עכשיו, השומר יסגור את השער וילך להפסקת קפה.",
    "אם לא תצאו עכשיו, הצלצול יתחיל בלעדיכם.",
    "אם לא תצאו עכשיו, הכיתה תתחיל בלעדיכם.",
    "אם לא תצאו עכשיו, המורה תרשום אתכם בשיעור הראשון.",
    "אם לא תצאו עכשיו, האוטובוס יביט בכם מהחלון וימשיך הלאה.",
    "אם לא תצאו עכשיו, ההפסקה תתחיל עוד לפני שתגיעו.",
    "אם לא תצאו עכשיו, הספרייה תיסגר ואתם עוד בדלת.",
    "אם לא תצאו עכשיו, תזכו להיכנס לכיתה כמו כוכבים: כולם יסתכלו עליכם.",
    "אם לא תצאו עכשיו, תצטרכו להמציא למורה תירוץ ממש טוב.",
    "אם לא תצאו עכשיו, אפילו השעון מתחיל להרגיש לא בנוח.",
    "אם לא תצאו עכשיו, יהיה לכם תירוץ חדש לספר לחברים.",
    "אם לא תצאו עכשיו, הדגים באקווריום כבר יתחילו לדאוג.",
    "אם לא תצאו עכשיו, הצמחים יקבלו יותר תשומת לב מכם.",
    "אם לא תצאו עכשיו, המזכירה כבר תתחיל לחפש אתכם ברשימה.",
]


def late_message(day: dt.date) -> str:
    o = day.toordinal()
    return f"שבע חמישים! אתם ממש מאחרים. {LATE_LINES[o % len(LATE_LINES)]}"


# ---------- Playback ----------
def get_tts_url(token: str, message: str) -> tuple[str | None, str | None]:
    """Pre-generate the TTS audio and return its URL (so the chime flows straight into speech)."""
    for engine, lang, options in (TTS_PRIMARY, TTS_FALLBACK):
        code, body = ha_post(token, "/api/tts_get_url", {
            "engine_id": engine, "message": message, "language": lang, "options": options, "cache": True,
        })
        if code == 200:
            try:
                url = json.loads(body)["url"]
                log(f"tts generated via {engine} ({lang})")
                return url, engine
            except Exception:
                pass
        log(f"tts_get_url via {engine} failed: HTTP {code} {body[:200]}")
    return None, None


def play_media(token: str, url: str) -> int:
    code, _ = ha_post(token, "/api/services/media_player/play_media",
                      {"entity_id": MEDIA_PLAYER, "media_content_id": url, "media_content_type": "music"})
    return code


def get_player_state(token: str) -> str:
    req = urllib.request.Request(f"{HA}/api/states/{MEDIA_PLAYER}")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8", "ignore")).get("state", "")
    except Exception:
        return ""


def play_sequence(token: str, chime: bool, tts_url: str, volume: float) -> bool:
    ha_post(token, "/api/services/media_player/volume_set",
            {"entity_id": MEDIA_PLAYER, "volume_level": volume})
    if chime:
        code = play_media(token, CHIME_URL)
        log(f"chime play_media -> HTTP {code}")
        # Wait until the chime has actually started AND finished (instead of a fixed sleep),
        # so the speech follows immediately without a silent gap.
        t0 = time.time()
        seen_playing = False
        while time.time() - t0 < 10:
            st = get_player_state(token)
            if st == "playing":
                seen_playing = True
            elif seen_playing and st in ("idle", "off", "paused", "unknown", "unavailable", ""):
                break
            time.sleep(0.15)
    code = play_media(token, tts_url)
    log(f"speech play_media -> HTTP {code}")
    return code == 200


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["morning", "leave", "late"], default="morning")
    ap.add_argument("--dry-run", action="store_true", help="print the message, don't play")
    ap.add_argument("--date", help="simulate date YYYY-MM-DD")
    ap.add_argument("--force", action="store_true", help="don't skip holidays")
    ap.add_argument("--no-chime", action="store_true", help="skip the chime")
    ap.add_argument("--volume", type=float, default=VOLUME, help="playback volume 0..1 (default 0.5)")
    args = ap.parse_args()

    now = dt.datetime.now(TZ)
    day = dt.date.fromisoformat(args.date) if args.date else now.date()

    if args.date is None and day.weekday() == 5:  # Saturday (Python: Mon=0..Sun=6)
        log("skip: Saturday")
        return 0

    if not args.force:
        try:
            hol = holiday_for(day)
        except Exception as e:
            log(f"hebcal error: {type(e).__name__}: {e} — proceeding without holiday check")
            hol = None
        if hol:
            log(f"skip: holiday {hol} ({day})")
            if args.dry_run:
                print(f"[skip] holiday: {hol}")
            return 0

    if args.part == "morning":
        try:
            w = get_weather(day)
        except Exception as e:
            log(f"weather error: {type(e).__name__}: {e}")
            return 1
        msg = morning_message(day, w)
    elif args.part == "leave":
        msg = leave_message(day)
    else:
        msg = late_message(day)

    log(f"message [{args.part}] ({day}): {msg}")
    if args.dry_run:
        print(msg)
        return 0

    token = TOKEN_FILE.read_text(encoding="utf-8").strip()
    url, engine = get_tts_url(token, msg)
    if not url:
        log("ERROR: failed to generate TTS audio")
        return 1
    if not play_sequence(token, not args.no_chime, url, args.volume):
        log("ERROR: failed to play TTS audio on media player")
        return 1
    log(f"spoken via {engine}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
