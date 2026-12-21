# lenovo-gemini-watch

ניטור יומי של הזמינות הרשמית של Gemini for Home לישראל ולעברית.

## מה זה עושה

`watch_gemini_availability.py` שולף את דף העזרה הרשמי של Google:
https://support.google.com/googlehome/answer/16618650 (טבלת Countries & languages with early access)
ובודק אם `Israel` או `Hebrew` מופיעים בטבלה. כשהם מופיעים בפעם הראשונה — נשלחת התראת ntfy
לנושא המוגדר ב-`~/.config/takeout-pipeline/ntfy.env` (הערכים לא מודפסים).

- מצב: `state.json`; לוג: `watch.log`
- cron (ב-crontab של leoweins): כל יום ב-09:07
  `7 9 * * * /usr/bin/python3 /home/leoweins/lenovo-gemini-watch/watch_gemini_availability.py >> cron.out 2>&1`
- בדיקה ידנית: `python3 watch_gemini_availability.py --force-check`
- בדיקת ntfy: `python3 watch_gemini_availability.py --test-ntfy`

## מצב נכון ל-21/12/2026

ישראל: לא ברשימה. עברית: לא ברשימה.
(28 מדינות, 13 שפות; ב-15/12/2026 הצטרפו Brazil, Colombia, India, Singapore, South Korea, Taiwan.)
