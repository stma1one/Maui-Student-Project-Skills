# פרק לדוגמה (UI): מסך מסלולי טיול (`TripMapPage`)

> **דוגמת זהב (Lazy-Loaded Reference):** פרק זה מדגים עמידה מלאה בכלל 5 השלבים (`Producer-Before-Consumer`, הסבר מקדים לפני קוד, טבלת חברים אטומית + הערת `BaseViewModel`, תרשים `UI Layout Anatomy`, בנייה מדורגת עם `[NEW-START]`/`[NEW-END]`, קובץ מלא כסימוכין לאחר תרגול, ו-Checkpoint עצמאי). מאומת אוטומטית ב-CI תחת `Validate-Learning-Book.py --strict-guides`.

## המטרה והזרימה

1. המשתמש פותח את מסך `TripMapPage` ורואה רשימת טיולים מסוננת לפי סטטוס (`All` או `Active`).
2. לחיצה על כפתור הרענון מפעילה את `RefreshTripsCommand` ב-`TripMapViewModel`, שמציג אינדיקטור טעינה (`IsLoading`) וקורא ל-`ITripService`.
3. `StatusColorConverter` מתרגם את שדה הסטטוס לצבע תגית במסך, והרשימה מתעדכנת אוטומטית באמצעות `ObservableCollection<TripStop>`.

## מפת הבלוקים

| בלוק / שכבה | קובץ ושכבה | מטרה | ראיית אימות |
| :--- | :--- | :--- | :--- |
| Model | `Models/TripStop.cs` | ייצוג תחנת טיול בודדת | בנייה נקייה (`dotnet build`) |
| Service | `Services/ITripService.cs` | חוזה אסינכרוני לשליפת תחנות | בדיקת יחידה עם שירות דמה |
| ViewModel | `ViewModels/TripMapViewModel.cs` | ניהול רשימה, סינון ופקודת רענון | `dotnet test` על `LoadTripsAsync` |
| Converter | `Converters/StatusColorConverter.cs` | מיפוי סטטוס לצבע תצוגה | בדיקת `Convert("Active")` |
| View + Code-Behind | `Views/TripMapPage.xaml` / `.cs` | פריסת מסך וחיבור `BindingContext` | צילום מסך / `UI Layout Anatomy` |

## 1. מודל וחוזה שירות (`TripStop`, `ITripService`)

`TripStop` הוא מודל נתונים קצר (`< 25` שורות) המחזיק שם תחנה וסטטוס, ו-`ITripService` מגדיר חוזה אסינכרוני המפריד את שכבת התצוגה ממקור הנתונים.

```csharp
namespace SampleApp.Models;

public sealed class TripStop
{
    public string Name { get; set; } = string.Empty;
    public string Status { get; set; } = "Active";
}
```

```csharp
namespace SampleApp.Services;

public interface ITripService
{
    Task<IReadOnlyList<TripStop>> GetStopsAsync(string statusFilter);
}
```

## 2. שכבת הלוגיקה (`TripMapViewModel`)

**מה הרכיב עושה ומה מטרתו:** `TripMapViewModel` מנהל את מצב המסך, מחזיק את אוסף התחנות המוצג ב-`CollectionView`, וחושף פקודת רענון בטוחה מפני לחיצות כפולות.

**איך הרכיב עובד (פירוק לוגי):**
- מזריק את `ITripService` בבנאי כדי לאפשר החלפה קלה בבדיקות יחידה.
- שומר את הסינון הפעיל בתכונה `SelectedStatus` ומודיע ל-UI על כל שינוי באמצעות `OnPropertyChanged()`.
- בעת הפעלת `RefreshTripsCommand`, מדליק `IsLoading`, טוען נתונים אסינכרונית בתוך `try`/`catch`/`finally`, ומעדכן את `Stops`.

### שדות, תכונות ופעולות ב-`TripMapViewModel`

| רכיב (`Member`) | טיפוס C# (`Type`) | תפקיד במחלקה |
| :--- | :--- | :--- |
| `_tripService` | `private readonly ITripService` | שירות הנתונים המוזרק בבנאי |
| `Stops` | `ObservableCollection<TripStop>` | אוסף תחנות המוצג ב-`CollectionView` |
| `SelectedStatus` | `string` | סטטוס סינון נוכחי (`"All"` / `"Active"`) |
| `RefreshTripsCommand` | `ICommand` | פקודת רענון רשימת התחנות |
| `LoadTripsAsync()` | `Task` | טעינה אסינכרונית עם טיפול בשגיאות |

> **חברים מורשים מ-`BaseViewModel` בשימוש ב-XAML:** `Title` (`string`), `IsLoading` (`bool`), `ErrorMessage` (`string?`).

```csharp
using System.Collections.ObjectModel;
using System.Windows.Input;
using SampleApp.Models;
using SampleApp.Services;

namespace SampleApp.ViewModels;

public sealed class TripMapViewModel : BaseViewModel
{
    private readonly ITripService _tripService;
    private string _selectedStatus = "All";

    public ObservableCollection<TripStop> Stops { get; } = new();
    public ICommand RefreshTripsCommand { get; }

    public TripMapViewModel(ITripService tripService)
    {
        _tripService = tripService;
        Title = "מפת תחנות";
        RefreshTripsCommand = new Command(async () => await LoadTripsAsync(), () => !IsLoading);
    }

    public string SelectedStatus
    {
        get => _selectedStatus;
        set
        {
            if (_selectedStatus == value) return;
            _selectedStatus = value;
            OnPropertyChanged();
        }
    }

    public async Task LoadTripsAsync()
    {
        if (IsLoading) return;
        IsLoading = true;
        ErrorMessage = null;
        try
        {
            var items = await _tripService.GetStopsAsync(SelectedStatus);
            Stops.Clear();
            foreach (var item in items)
            {
                Stops.Add(item);
            }
        }
        catch (Exception ex)
        {
            ErrorMessage = ex.Message;
        }
        finally
        {
            IsLoading = false;
        }
    }
}
```

## 3. מתווך UI (`StatusColorConverter` — מיד לפני ה-View)

`StatusColorConverter` הוא ממיר קצר (`< 25` שורות) המתרגם את מחרוזת ה-`Status` לצבע תצוגה מבלי להכניס תלות ב-`Colors` לתוך ה-ViewModel.

```csharp
using System.Globalization;

namespace SampleApp.Converters;

public sealed class StatusColorConverter : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        return value?.ToString() == "Active" ? Colors.Teal : Colors.SlateGray;
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        throw new NotSupportedException();
    }
}
```

## 4. מסך התצוגה (`TripMapPage.xaml` ו-`TripMapPage.xaml.cs`)

### 4.1 אנטומיית פריסת המסך (`UI Layout Anatomy`)

![אנטומיית פריסת המסך — TripMapPage](ref-02-states-and-anatomy.png)

> *(איור ייחוס מדגמי; בפרויקט ממשי מפיקים את `Learning/Images/TripMapPage-Layout-Anatomy.png` בעזרת `Scripts/Generate-Layout-Anatomy.py` מצילום חי של `MAUI DevFlow` או ממוקאפ HTML).*

### 4.2 בניית `TripMapPage.xaml` בשלבים

#### שלב א': מעטפת הדף ורישום משאבים

**מטרת השלב ודגשים:** הגדרת `ContentPage` בכיוון `RightToLeft`, קישור `x:DataType` ל-compiled bindings ורישום `StatusColorConverter` במשאבי הדף.

```xml
<!-- [NEW-START] -->
<ContentPage xmlns="http://schemas.microsoft.com/dotnet/2021/maui"
             xmlns:x="http://schemas.microsoft.com/winfx/2009/xaml"
             xmlns:vm="clr-namespace:SampleApp.ViewModels"
             xmlns:conv="clr-namespace:SampleApp.Converters"
             x:Class="SampleApp.Views.TripMapPage"
             x:DataType="vm:TripMapViewModel"
             Title="{Binding Title}"
             FlowDirection="RightToLeft">
    <ContentPage.Resources>
        <conv:StatusColorConverter x:Key="StatusColorConverter" />
    </ContentPage.Resources>
<!-- [NEW-END] -->
    <!-- שלב ב': כאן ייבנה ה-Grid הראשי עם CollectionView וכפתור הרענון -->
</ContentPage>
```

#### שלב ב': הוספת שלד `Grid`, `CollectionView` וכפתור רענון

**מטרת השלב ודגשים:** חלוקת הדף ל-3 שורות (`Auto,*,Auto`) כך שהרשימה תופסת את מרכז המסך וכפתור הרענון נשאר מקובע בתחתית.

```xml
<ContentPage xmlns="http://schemas.microsoft.com/dotnet/2021/maui"
             xmlns:x="http://schemas.microsoft.com/winfx/2009/xaml"
             xmlns:vm="clr-namespace:SampleApp.ViewModels"
             xmlns:models="clr-namespace:SampleApp.Models"
             xmlns:conv="clr-namespace:SampleApp.Converters"
             x:Class="SampleApp.Views.TripMapPage"
             x:DataType="vm:TripMapViewModel"
             Title="{Binding Title}"
             FlowDirection="RightToLeft">
    <ContentPage.Resources>
        <conv:StatusColorConverter x:Key="StatusColorConverter" />
    </ContentPage.Resources>
<!-- [NEW-START] -->
    <Grid RowDefinitions="Auto,*,Auto" Padding="16" RowSpacing="12">
        <ActivityIndicator Grid.Row="0" IsRunning="{Binding IsLoading}" IsVisible="{Binding IsLoading}" />
        <CollectionView Grid.Row="1" ItemsSource="{Binding Stops}" AutomationId="TripStopsList">
            <CollectionView.ItemTemplate>
                <DataTemplate x:DataType="models:TripStop">
                    <Border StrokeShape="RoundRectangle 10" Padding="12" Margin="0,4">
                        <VerticalStackLayout Spacing="4">
                            <Label Text="{Binding Name}" FontAttributes="Bold" />
                            <Label Text="{Binding Status}"
                                   TextColor="{Binding Status, Converter={StaticResource StatusColorConverter}}" />
                        </VerticalStackLayout>
                    </Border>
                </DataTemplate>
            </CollectionView.ItemTemplate>
        </CollectionView>
        <Button Grid.Row="2" Text="רענן תחנות" Command="{Binding RefreshTripsCommand}" AutomationId="RefreshBtn" />
    </Grid>
<!-- [NEW-END] -->
</ContentPage>
```

> [!NOTE]
> **שיקול עיצובי:** בחרנו ב-`Grid` עם `RowDefinitions="Auto,*,Auto"` במקום `ScrollView` עוטף, כי `CollectionView` מנהל וירטואליזציה וגלילה פנימית בעצמו.

#### הקוד המלא של `TripMapPage.xaml` (סימוכין לאימות לאחר תרגול)

<!-- [COMPLETE-FILE] -->
```xml
<ContentPage xmlns="http://schemas.microsoft.com/dotnet/2021/maui"
             xmlns:x="http://schemas.microsoft.com/winfx/2009/xaml"
             xmlns:vm="clr-namespace:SampleApp.ViewModels"
             xmlns:models="clr-namespace:SampleApp.Models"
             xmlns:conv="clr-namespace:SampleApp.Converters"
             x:Class="SampleApp.Views.TripMapPage"
             x:DataType="vm:TripMapViewModel"
             Title="{Binding Title}"
             FlowDirection="RightToLeft">
    <ContentPage.Resources>
        <conv:StatusColorConverter x:Key="StatusColorConverter" />
    </ContentPage.Resources>
    <Grid RowDefinitions="Auto,*,Auto" Padding="16" RowSpacing="12">
        <ActivityIndicator Grid.Row="0" IsRunning="{Binding IsLoading}" IsVisible="{Binding IsLoading}" />
        <CollectionView Grid.Row="1" ItemsSource="{Binding Stops}" AutomationId="TripStopsList">
            <CollectionView.ItemTemplate>
                <DataTemplate x:DataType="models:TripStop">
                    <Border StrokeShape="RoundRectangle 10" Padding="12" Margin="0,4">
                        <VerticalStackLayout Spacing="4">
                            <Label Text="{Binding Name}" FontAttributes="Bold" />
                            <Label Text="{Binding Status}"
                                   TextColor="{Binding Status, Converter={StaticResource StatusColorConverter}}" />
                        </VerticalStackLayout>
                    </Border>
                </DataTemplate>
            </CollectionView.ItemTemplate>
        </CollectionView>
        <Button Grid.Row="2" Text="רענן תחנות" Command="{Binding RefreshTripsCommand}" AutomationId="RefreshBtn" />
    </Grid>
</ContentPage>
```

### 4.3 `TripMapPage.xaml.cs` (קובץ קצר `< 40` שורות — נלמד ישירות ללא כפילות מיותרת)

```csharp
using SampleApp.ViewModels;

namespace SampleApp.Views;

public partial class TripMapPage : ContentPage
{
    private readonly TripMapViewModel _viewModel;

    public TripMapPage(TripMapViewModel viewModel)
    {
        InitializeComponent();
        _viewModel = viewModel;
        BindingContext = _viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        await _viewModel.LoadTripsAsync();
    }
}
```

## 5. חיווט לפרויקט, מעבדת ניסויים ו-Checkpoint עצמאי

### חיווט לפרויקט (`MauiProgram.cs`)

```csharp
// [NEW-START]
builder.Services.AddSingleton<ITripService, TripService>();
builder.Services.AddTransient<TripMapViewModel>();
builder.Services.AddTransient<TripMapPage>();
// [NEW-END]
```

### מה קורה אם אשנה את הערכים? (מעבדת ניסויים)

| פרמטר | ערך נוכחי | שינוי והשפעה על המסך |
| :--- | :--- | :--- |
| `RowSpacing` ב-`Grid` | `12` | הגדלה ל-`24` תרווח את המרווחים ותקטין מעט את שטח הרשימה |
| `StrokeShape` ב-`Border` | `RoundRectangle 10` | שינוי ל-`RoundRectangle 20` יהפוך את כרטיסי התחנה למעוגלים יותר |

### Checkpoint עצמאי לתלמיד

- **חיזוי:** מה יקרה אם נסיר את `if (IsLoading) return;` מתוך `LoadTripsAsync()` והמשתמש ילחץ פעמיים במהירות על כפתור הרענון?
- **משימת העברה (ללא העתקה):** הוסף סטטוס שלישי `"Completed"` ל-`StatusColorConverter` כך שיוצג בצבע `Colors.ForestGreen`, וכתוב בדיקת יחידה המאמתת את 3 הסטטוסים.
