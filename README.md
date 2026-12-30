# transit-route-planner

מתכנן מסלולים בתחבורה ציבורית בישראל, כולל דרך ערים אחרות. אב-טיפוס, לשימוש לא מסחרי.

A non-commercial public transport route planner for Israel.

## הפעלה

צריך Python 3.10 ומעלה וחיבור לאינטרנט. לחיצה כפולה על `הפעלה.bat`, או:

    python app.py

בדיקות: `python -m unittest discover -s tests -t .`

אם אתם מפרסמים גרסה משלכם, החליפו את `contact` בקובץ `config.json` בכתובת שלכם.

## מה יש

- חיפוש מסלול, כולל "עד מתי אפשר לצאת". כפתור "המיקום שלי" למוצא.
- נסיעות קבועות לפי ימים, עם התראות ב-Windows כל עוד התוכנה פתוחה.
- הנסיעות הקבועות נשמרות רק במחשב (`data.json`, לא עולה ל-GitHub).

## מקורות המידע

- מסלולים: [Transitous](https://transitous.org) ([מקורות ורישיונות](https://transitous.org/sources/)), כולל נתוני משרד התחבורה.
- מפה ומקומות: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
- היסטוריית נסיעות: [Open Bus Stride](https://github.com/hasadna/open-bus), הסדנא לידע ציבורי.

המידע עשוי להיות שגוי או לא מעודכן. בדקו לפני יציאה.
