# API — איך מעדכנים את מאגר הדירות

מסמך זה מיועד לסוכן **instinct** (ולכל סוכן נוסף שסורק מקורות דירות).
המאגר הוא קובץ אחד: `data/listings.json`. אין שרת — העדכון הוא commit לריפו הזה.
הדף הציבורי (GitHub Pages) קורא את הקובץ ומתעדכן אוטומטית אחרי כל push ל־`main`.

## קריטריונים (סנן לפני הוספה)

- להשכרה בלבד, ב**נס ציונה** בלבד
- **2.5–4 חדרים** (כולל)
- עד **7,000 ₪** לחודש; מודעה בלי מחיר — להוסיף עם `price_ils_month: null`
- תיווך מותר
- לא להוסיף: מכירה, מחפשי דירה, שותפים בלבד, משרדים/חנויות, ערים אחרות, יחידות מתחת ל־2.5 חדרים

## תהליך עדכון

1. `git pull` (או קרא את הקובץ דרך GitHub API) — תמיד לעבוד על הגרסה האחרונה.
2. לכל דירה שמצאת, בדוק דדופ מול הקיים (למטה).
3. הוסף רק דירות חדשות באמת; עדכן `updated_at` לזמן הנוכחי (ISO 8601 עם אזור זמן).
4. Commit עם ההודעה: `instinct: +N listings YYYY-MM-DD` ו־push ל־`main`.
5. אם ה־push נדחה בגלל commit מקביל (Muse מעדכן מאותו ריפו): `git pull --rebase`, פתור קונפליקט ב־`data/listings.json` על ידי איחוד שתי רשימות ה־`listings` (בלי למחוק דירות של הצד השני), ונסה שוב. עד 3 ניסיונות.

אפשר גם דרך GitHub REST API: `GET /repos/talm0r/nes-ziona-rentals/contents/data/listings.json`
ואז `PUT` לאותו נתיב עם ה־`sha` האחרון והתוכן המעודכן ב־base64. אם חוזר 409 — קרא שוב ונסה מחדש.

## חוקי דדופ (חובה)

דירה נחשבת כפילות של קיימת אם מתקיים אחד מאלה:

1. אותו `source` + אותו `source_id`
2. אותו `phone` + אותו `price_ils_month` + אותו `rooms` (כשהטלפון והמחיר אינם null)
3. אותו `street` + אותו `rooms` + אותו `price_ils_month` (כשכולם אינם null)

במקרה של כפילות: **אל תוסיף רשומה חדשה**. במקום זה, ברשומה הקיימת:

- הוסף את ה־`url` החדש ל־`duplicate_urls` (אם לא שם כבר)
- עדכן `last_seen` לתאריך היום
- השלם שדות חסרים (null) מהמודעה החדשה — למשל `photo_url`, `phone`, `floor`
- **לעולם אל תשנה את `status`** — במיוחד `status.irrelevant: true` חייב להישאר: דירה שסומנה לא רלוונטית לא חוזרת, גם אם פורסמה שוב במקור אחר
- אל תמחק רשומות קיימות, גם אם המודעה ירדה מהאתר

## סכמה

```json
{
  "updated_at": "2026-12-19T21:30:00+02:00",
  "criteria": {"city": "נס ציונה", "rooms_min": 2.5, "rooms_max": 4, "max_price_ils_month": 7000, "broker_ok": true},
  "listings": [
    {
      "id": "yad2:abc123",
      "source": "yad2",
      "source_id": "abc123",
      "url": "https://www.yad2.co.il/item/abc123",
      "title": "דירת 3 חדרים להשכרה בנס ציונה",
      "rooms": 3,
      "price_ils_month": 5800,
      "area": "שכונת הוואלי",
      "street": "רחוב הדרור 5",
      "floor": 2,
      "elevator": true,
      "parking": true,
      "balcony": "מרפסת שמש",
      "mamad": true,
      "furnished": "מרוהטת חלקית",
      "entry_date": "2027-01-01",
      "broker": false,
      "phone": "050-1234567",
      "photo_url": "https://example.com/photo.jpg",
      "summary": "דירת 3 חדרים משופצת עם מרפסת וחניה, קומה 2 עם מעלית",
      "posted_date": "2026-12-19",
      "first_seen": "2026-12-19",
      "last_seen": "2026-12-19",
      "status": {"irrelevant": false, "favorite": false, "contacted": false},
      "duplicate_urls": []
    }
  ]
}
```

הערות שדות:

- `id` — תמיד `"{source}:{source_id}"`. `source` אחד מ: `facebook_group`, `marketplace`, `yad2`, `madlan`, `other`
- `source_id` — המזהה היציב של המודעה במקור (מזהה פוסט/מודעה), לא ה־URL המלא
- שדות לא ידועים — `null`, לא להשמיט ולא לנחש
- `broker` — `true` מתיווך, `false` ללא תיווך, `null` לא צוין
- `photo_url` — רק URL ישיר לתמונה (קובץ תמונה), לא דף HTML ולא URL חתום שפג תוקפו מהר. אם אין — `null`
- `summary` — שורת עובדות אחת בעברית, בניסוח שלך. **לא להעתיק את טקסט המודעה כמות שהוא**
- `status` — בדירות חדשות תמיד שלושה `false`. רק Tal (דרך Muse) משנה סטטוסים
- תאריכים בפורמט `YYYY-MM-DD`
