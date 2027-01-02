# פרק לדוגמה (ללא UI): שירות סנכרון API ומנוע תור (`TripSyncService`)

> **דוגמת זהב (Lazy-Loaded Reference — Non-UI Chapter):** פרק זה מדגים כתיבת מדריך לפרק לוגיקה/שירות/API ללא מסך UI: כולל **חריגה מנומקת בשורה אחת מסדר השכבות**, תרשים רצף Mermaid במקום מוקאפ מסך, טבלת חברים אטומית, מעבדת ניסויים לפרמטרים מספריים, ואימות באמצעות `xUnit`. מאומת אוטומטית ב-CI תחת `Validate-Learning-Book.py --strict-guides`.

## המטרה והזרימה

1. האפליקציה קוראת ל-`TripSyncService.SyncPendingAsync()` כדי לשלוח נתונים ממתינים לשרת מרוחק.
2. השירות מפעיל מנגנון ניסיונות חוזרים (`MaxRetries`) עם השהיה מדורגת (`BaseDelayMs`) בעת שגיאת רשת זמנית.
3. בסיום, השירות מחזיר `SyncSummary` המפרט כמה פריטים נשלחו בהצלחה וכמה נכשלו, ללא תלות בפקדי UI.

## מפת הבלוקים

| בלוק / שכבה | קובץ ושכבה | מטרה | ראיית אימות |
| :--- | :--- | :--- | :--- |
| DI Wiring *(חריגה מנומקת)* | `Extensions/MauiAppBuilderExtensions.cs` | רישום `HttpClient` ממוען לפני השירות | `dotnet build` |
| Model / DTO | `Models/SyncSummary.cs` | סיכום תוצאת סנכרון (בלתי ניתן לשינוי) | בדיקת יחידה |
| Service / Engine | `Services/TripSyncService.cs` | שליחה אסינכרונית עם מנגנון Retry | `dotnet test` (3 תרחישים) |

> **חריגה מנומקת מסדר השכבות:** בפרק זה מציגים את רישום ה-`HttpClient` לפני מימוש `TripSyncService` מפני שהבנאי של השירות תלוי ישירות ב-`HttpClient` מוגדר מראש (timeout ו-`BaseAddress`) לצורך הרצת בדיקת עשן ראשונית.

## 1. זרימת הנתונים לפני הקוד (תרשים רצף)

```mermaid
sequenceDiagram
    participant Caller as ViewModel / Worker
    participant Svc as TripSyncService
    participant API as Remote REST API
    Caller->>Svc: SyncPendingAsync(items, ct)
    loop Up to MaxRetries
        Svc->>API: POST /api/trips
        alt HTTP 200 OK
            API-->>Svc: 200 OK
        else Transient HttpRequestException
            Svc->>Svc: Task.Delay(BaseDelayMs * attempt)
        end
    end
    Svc-->>Caller: SyncSummary(SentCount, FailedCount)
```

## 2. רישום תשתית `HttpClient` (`MauiAppBuilderExtensions.cs`)

```csharp
// [NEW-START]
builder.Services.AddHttpClient<ITripSyncService, TripSyncService>(client =>
{
    client.BaseAddress = new Uri("https://api.example.edu/");
    client.Timeout = TimeSpan.FromSeconds(10);
});
// [NEW-END]
```

## 3. מודל תוצאה (`SyncSummary`)

`SyncSummary` הוא `record` קצר (`< 25` שורות) המחזיר סיכום ברור של כמות הפריטים שסונכרנו ונכשלו.

```csharp
namespace SampleApp.Models;

public sealed record SyncSummary(int SentCount, int FailedCount);
```

## 4. מנוע הסנכרון (`TripSyncService`)

**מה הרכיב עושה ומה מטרתו:** `TripSyncService` שולח רשימת מזהי טיולים לשרת מרוחק תוך הגנה מפני נפילות רשת רגעיות וכיבוד ביטול (`CancellationToken`).

**איך הרכיב עובד (פירוק לוגי):**
- מקבל `HttpClient` מוזרק בבנאי (ללא יצירת `new HttpClient()` בתוך פעולה, כדי למנוע דליפת sockets).
- עובר בלולאה על כל פריט ומנסה לשלוח אותו עד `MaxRetries` פעמים.
- במקרה של `HttpRequestException`, ממתין `BaseDelayMs * attempt` מילישניות לפני ניסיון חוזר; אם כל הניסיונות נכשלו, מונה את הפריט כ-`failed`.

### שדות, תכונות ופעולות ב-`TripSyncService`

| רכיב (`Member`) | טיפוס C# (`Type`) | תפקיד במחלקה |
| :--- | :--- | :--- |
| `_httpClient` | `private readonly HttpClient` | לקוח HTTP המוזרק מ-DI |
| `MaxRetries` | `private const int` | מספר ניסיונות חוזרים מרבי לכל פריט (`3`) |
| `BaseDelayMs` | `private const int` | השהיית בסיס במילישניות בין ניסיונות (`250`) |
| `SyncPendingAsync(IReadOnlyList<string>, CancellationToken)` | `Task<SyncSummary>` | מסנכרן את הרשימה ומחזיר סיכום הצלחות/כישלונות |

```csharp
using System.Net.Http.Json;
using SampleApp.Models;

namespace SampleApp.Services;

public sealed class TripSyncService : ITripSyncService
{
    private readonly HttpClient _httpClient;
    private const int MaxRetries = 3;
    private const int BaseDelayMs = 250;

    public TripSyncService(HttpClient httpClient)
    {
        _httpClient = httpClient;
    }

    public async Task<SyncSummary> SyncPendingAsync(
        IReadOnlyList<string> tripIds,
        CancellationToken ct = default)
    {
        int sent = 0;
        int failed = 0;

        foreach (var id in tripIds)
        {
            bool succeeded = false;
            for (int attempt = 1; attempt <= MaxRetries; attempt++)
            {
                ct.ThrowIfCancellationRequested();
                try
                {
                    using var response = await _httpClient.PostAsJsonAsync("api/trips", new { id }, ct);
                    if (response.IsSuccessStatusCode)
                    {
                        succeeded = true;
                        break;
                    }
                }
                catch (HttpRequestException)
                {
                    if (attempt == MaxRetries)
                    {
                        break;
                    }
                }

                await Task.Delay(BaseDelayMs * attempt, ct);
            }

            if (succeeded)
            {
                sent++;
            }
            else
            {
                failed++;
            }
        }

        return new SyncSummary(sent, failed);
    }
}
```

> [!IMPORTANT]
> **שיקול עיצובי:** הפרדנו בין שגיאת רשת זמנית (`HttpRequestException`) לבין בקשת ביטול (`OperationCanceledException`), כדי שהשירות לא יבלע ביטול יזום של המשתמש.

## 5. מה קורה אם אשנה את הערכים? (מעבדת ניסויים)

| פרמטר וערך נוכחי | הגדלת הערך | הקטנת הערך |
| :--- | :--- | :--- |
| `MaxRetries = 3` | עמידות גבוהה יותר לניתוקים קצרים, אך זמן המתנה ארוך יותר כשהשרת כבוי | כישלון מהיר יותר וזמן תגובה קצר, אך רגישות גבוהה להפרעות רשת רגעיות |
| `BaseDelayMs = 250` | מקל עומס על השרת בין ניסיונות חוזרים, אך מאריך את זמן הסנכרון הכולל | סנכרון מהיר יותר, אך עלול להציף שרת עמוס בבקשות צפופות |

## 6. אימות (`xUnit`) ו-Checkpoint עצמאי

- **אימות:** להריץ `dotnet test` עם בדיקת יחידה המדמה `HttpMessageHandler` שמחזיר שגיאה בניסיון הראשון ו-`200 OK` בניסיון השני, ולוודא שמתקבל `SyncSummary(SentCount: 1, FailedCount: 0)`.
- **Checkpoint עצמאי:** מדוע אסור ליצור `new HttpClient()` בתוך לולאת ה-`foreach`, ואיזו בדיקת יחידה תוסיף כדי לוודא ש-`CancellationToken` מבוטל עוצר מיד את הלולאה?
