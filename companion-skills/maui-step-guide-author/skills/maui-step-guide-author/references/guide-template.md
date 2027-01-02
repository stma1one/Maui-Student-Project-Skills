# MAUI Learning-Book Chapter Template

Use this template as a structure, not as filler. Remove sections that do not help the current student, but never invent project facts to fill them. Write explanations in Hebrew while keeping code and technical identifiers in English.

**Pedagogical Rules (Non-Negotiable):**
- Always open with `## המטרה והזרימה` (what the user gets -> numbered step-by-step flow -> what we build in code).
- **5-Stage High-School Chapter Decomposition (Standard for Every Core Class / Feature):**
  1. **Producer-Before-Consumer Layer Order (Strong Default + Justified Exception):** Present components in dependency order: **Models / DTOs -> Services / Engines -> ViewModel -> UI Helpers (`Converters`, `Behaviors`, `Triggers`, `IDrawable`) -> View (`XAML` -> `Code-Behind`) -> App Wiring**. Never present a UI helper before the ViewModel/Model/Engine data it consumes unless an explicit dependency reverses it (e.g., a ViewModel instantiating an `IDrawable` directly or DI wiring needed for an early runnable milestone), in which case state the exception in one sentence.
  2. **Pre-Code Prose Analysis & Visual Diagram First (Tiered by Complexity):** Before every **core class** (`ViewModel`, `Service`, `Engine`, screen, or complex helper), write a concise Hebrew prose breakdown: **2–3 sentences** explaining *(a) מה הרכיב עושה ומה מטרתו* and **3–5 concise bullets** explaining *(b) איך הרכיב/הפעולה עובד (פירוק לוגי)*. For **small/trivial DTOs or short converters (< ~25 lines)**, write **1–2 concise sentences** rather than padding. Short inline Hebrew comments inside code are welcome when helpful, but never replace pre-code prose analysis. Present an annotated visual diagram *before* code: for UI screens, show a source-agnostic **UI Layout Anatomy (`אנטומיית פריסת המסך`)** grounded in a live **`MAUI DevFlow`** runtime screenshot (`*-live.png` / `*-android.png`) whenever Route A captured one, or an **HTML mockup** (`*-overview.png`) as fallback — never informal metaphors such as "צילום רנטגן". For non-UI / logic / engine / API chapters, show a state diagram, forces/coordinates diagram, MVVM loop, sequence flow, or JSON-to-model mapping diagram. When creating a new diagram, consult only the matching reference image in `references/examples/ref-01..07.png` (Lazy Loading).
  3. **Staged XAML & Code-Behind Construction with `[NEW-START]`/`[NEW-END]` Highlighting + `"שיקול עיצובי"` Callouts (3-Tier Pragmatic Default Budget):** Build XAML progressively in focused stages — **(a) Page shell & `Resources` -> (b) Main layout skeleton (`Grid` / `StackLayout` / `ScrollView`) -> (c+) Incremental build of the screen's core control(s) (e.g., `CollectionView`, `Map`, `CameraView`, `GraphicsView` + `GestureRecognizers`, or validated forms) -> (final) Complete assembled XAML**. Build Code-Behind (`*.xaml.cs`) in stages: **(a) Class definition, DI constructor & `BindingContext` -> (b) Lifecycle / async loading (`OnAppearing`) -> (final) Complete assembled file**. **Pragmatic default length budget** (guiding heuristic — override with a 1-line rationale if a short file is conceptually dense or a long file is purely repetitive): `< 40` lines — teach directly or in at most 2 concise stages without redundant whole-file duplication; `40–80` lines — 2–3 concise stages plus one complete assembled file at the end; `> 80` lines (or 3+ stages) — keep intermediate stages focused on the new delta with minimal context and print the complete assembled file once at the end. Every stage opens with a brief **"מטרת השלב ודגשים"** summary, marks omitted context with comments, and wraps **only** that stage's new lines between standalone comment markers `<!-- [NEW-START] -->` / `<!-- [NEW-END] -->` (XAML) or `// [NEW-START]` / `// [NEW-END]` (C#). Both `Export-Docs-Pdfs.py` and `Generate-Learning-Book-Pdf.py` render balanced markers with yellow `.hl-added` highlighting and a header legend (`ממורקר = הקוד החדש בשלב זה`). Pair key decisions with `> [!IMPORTANT]` or `> [!NOTE]` **"שיקול עיצובי"** callouts.
  4. **Parameter Tuning Lab (`"מה קורה אם אשנה את הערכים? — מעבדת ניסויים"`):** Whenever a class, engine, converter, or UI exposes tunable values, include a concise 3-column table — using `פרמטר וערך נוכחי | הגדלת הערך | הקטנת הערך` for numeric constants (speeds, thresholds, sizes, timeouts) or `פרמטר | ערך נוכחי | שינוי והשפעה על המסך` for discrete UI/color/enum/format choices.
  5. **Complete Assembled File + Explicit Wiring + Independent Verification:** After the staged blocks of a core file, show the **complete assembled file** (zero omission placeholders such as `/* ... */`, `// ... הושמט`, `<!-- ... -->`, `<!-- שלב א'... -->`, or `<!-- שורה 0: ... -->`; optionally preceded by `<!-- [COMPLETE-FILE] -->`, checked by `Validate-Learning-Book.py` as a warning by default and a blocking error under `--strict-guides`) as a **post-practice verification reference** — never replacing independent student prediction/completion/transfer tasks in `Checkpoint` and `Reflection and next step` — followed by explicit wiring (`MauiAppBuilderExtensions`, `AppShell`, `AndroidManifest`, `dotnet add package`), `Verify`, and `Checkpoint`.
- **Dedicated Atomic Class Member Tables (Real C# Types + Refined Private & Inherited Policy):** Give every **core class** its own dedicated member table (`### שדות, תכונות ופעולות ב-<ClassName>`) placed **above** its code block — never after code and never merged across multiple classes (optional for trivial < ~25-line DTOs/converters). Column 2 **MUST** state the **actual C# type** (`int`, `double`, `string`, `bool`, `DateTime`, `ICommand`, `Task`, `ObservableCollection<T>`, etc.) — never generic labels like `"Property"`, `"Field"`, or `"Method"`.
  - **One Row per Member:** Every public property, command, and method gets its own dedicated row — never merge multiple members onto one row (e.g., never `TotalMatches, TotalWins, BestScore` or `WinsOnly / FilterButtonText`).
  - **Private Field Policy:** Omit **only** mechanical private backing fields of public properties already listed in the table (e.g., `_winsOnly`, `_totalMatches`). **Keep** injected dependencies, Code-Behind ViewModel fields, tunable constants, and meaningful internal state (e.g., `private readonly IDatabaseService _databaseService`, `private readonly HistoryViewModel _viewModel`, `private readonly CancellationTokenSource _cts`, `private const double MaxSpeed`).
  - **Inherited Members in Use:** When XAML binds to properties inherited from `BaseViewModel` (e.g., `Title`, `IsLoading`, `ErrorMessage`), list them in a brief note directly below the table (or as individual rows — never grouped into one table row) so students can explain them in Bagrut defense.
- **C# Multi-Line Formatting Standard & Mandatory Fence Language Tags:** Format every C# property containing setter logic (`OnPropertyChanged()`), every multi-statement lambda/command, and every `foreach`/`catch`/`finally` block with clean 4-space multi-line indentation — never compress them onto a single line. Standard single-line auto-properties (`public string Name { get; set; }`) and simple one-line expression-bodied getters (`public bool HasItems => Items.Count > 0;`) remain allowed. Every fenced code block **MUST** declare an explicit language tag (`csharp`, `xml`, `xaml`, `json`, `bash`, `powershell`, `mermaid`, `text`, etc.); bare ` ``` ` / `~~~` fences emit a non-blocking `[WARN]` in `Validate-Learning-Book.py` by default for Minor-release compatibility (and fail under `--strict-guides`).
- **Stage & Diff Highlighting (`[NEW-START]` / `[NEW-END]` + Secondary `<mark>`):** Use balanced standalone comment markers `// [NEW-START]` / `// [NEW-END]` (C#) and `<!-- [NEW-START] -->` / `<!-- [NEW-END] -->` (XAML) for progressive stage construction and line-level edits to existing files (`AppShell.xaml`, `MauiProgram.cs`, DI extensions), omitting unchanged context with `// ... הושמט לצורך בהירות` or `<!-- ... -->` (never raw `// [+]` markers). Retain `<mark>...</mark>` inside `<pre>` only as an optional secondary tool for inline sub-line attribute edits on long XAML lines or backward compatibility.
- **Keep Guides Student-Facing:** Never mention internal agent infrastructure (`MAUI-Agent-Mode.json`, `maui-k12-baton-workflow`, `Baton Stage`, `Workflow Stage:`) or paste raw `@startuml` blocks inside student guides.

```markdown
# <Feature or Screen> – <student-facing title>

## המטרה והזרימה

- **מה המשתמש מקבל:** <observable result>
- **הזרימה צעד אחר צעד:**
  1. <step 1>
  2. <step 2>
  3. <step 3>
- **מה בונים בקוד (עובדות הפרויקט הנוכחיות):** <actual files, project names, and existing behavior>
- **למה זו אבן הדרך הבאה:** <connection to the agreed end goal>

## מיקום במפת הדרכים / Roadmap position

| Current state | This milestone | Next milestone | Crucial idea |
| --- | --- | --- | --- |
| <fact> | <small outcome> | <fact> | <concept> |

## מפת הבלוקים / Block map

| בלוק / שכבה | קובץ ושכבה | מטרה | ראיית אימות |
| :--- | :--- | :--- | :--- |
| <model/service/vm/helper/ui/wiring> | `<actual path>` | <why this layer owns it> | <snapshot, test, or manual check> |

## 1. מושגים חדשים והסבר לפני הקוד

- **`<TypeOrPattern>`:** <Concise explanation of why it exists before appearing in code.>

## 2. מודלים ושירותים (`Models` / `Services` — כשקיימים בפרק)

<Introduce Models/DTOs and Services/Engines first when this chapter creates or modifies them; omit if already built in a previous chapter.>

## 3. שכבת הלוגיקה / ה-ViewModel (`<ClassName>`)

**מה הרכיב עושה ומה מטרתו:** <2–3 sentences in Hebrew.>

**איך הרכיב עובד (פירוק לוגי):**
- <step 1>
- <step 2>
- <step 3>

### שדות, תכונות ופעולות ב-`<ClassName>`

| רכיב (`Member`) | טיפוס C# (`Type`) | תפקיד במחלקה |
| :--- | :--- | :--- |
| `_<dependency>` | `private readonly <IService>` | <injected dependency or meaningful internal state> |
| `<PropertyName>` | `<actual C# type>` | <dedicated row per public property/command/method> |

> **חברים מורשים מ-`BaseViewModel` בשימוש ב-XAML:** `Title` (`string`), `IsLoading` (`bool`), `ErrorMessage` (`string?`).

```csharp
// Clean 4-space multi-line C# formatting (never single-line setters/lambdas/foreach/catch)
```

## 4. מתווכי UI (`Converters` / `Behaviors` / `IDrawable` — מיד לפני ה-View)

<For small converters (< ~25 lines), 1–2 concise sentences explaining the bridge between ViewModel/Model and UI; for complex helpers/IDrawable, use the full prose breakdown + visual diagram.>

```csharp
// Full converter / helper implementation
```

## 5. מסך התצוגה (`<ScreenName>.xaml` ו-`<ScreenName>.xaml.cs`)

### 5.1 אנטומיית פריסת המסך (`UI Layout Anatomy`)

![אנטומיית פריסת המסך — <ScreenName>](../Images/<ScreenName>-Layout-Anatomy.png)

> *(כאשר המקור הוא צילום חי מ-`MAUI DevFlow` יש לציין זאת; כאשר נעשה שימוש במוקאפ HTML יש לציין במפורש שמדובר במודל לימודי).*

### 5.2 בניית `<ScreenName>.xaml` בשלבים

#### שלב א': מעטפת הדף (`ContentPage`) ורישום משאבים (`ContentPage.Resources`)

**מטרת השלב ודגשים:** <Brief explanation of this stage's goal.>

```xml
<!-- [NEW-START] -->
<ContentPage xmlns="http://schemas.microsoft.com/dotnet/2021/maui"
             x:Class="<AppNamespace>.Views.<ScreenName>">
    <ContentPage.Resources>
        <!-- Resource registrations -->
    </ContentPage.Resources>
<!-- [NEW-END] -->
    <!-- שלב ב': כאן ייבנה שלד הפריסה הראשי -->
</ContentPage>
```

#### שלב ב': שלד הפריסה והפקדים המרכזיים *(וחזרה על שלב ג' במסכים ארוכים)*

**מטרת השלב ודגשים:** <Explain layout rows/columns and core control bindings.>

> [!NOTE]
> **שיקול עיצובי:** <Why this layout/control/binding pattern was chosen over alternatives.>

#### הקוד המלא של `<ScreenName>.xaml`

```xml
<!-- Complete assembled XAML file with zero omitted rows or placeholder comments -->
```

### 5.3 בניית `<ScreenName>.xaml.cs` (Code-Behind) בשלבים

#### שלב א': בנאי DI וחיבור `BindingContext`

**מטרת השלב ודגשים:** <Why DI constructor injection is used and how BindingContext connects XAML.>

```csharp
public partial class <ScreenName> : ContentPage
{
// [NEW-START]
    private readonly <ScreenName>ViewModel _viewModel;

    public <ScreenName>(<ScreenName>ViewModel viewModel)
    {
        InitializeComponent();
        _viewModel = viewModel;
        BindingContext = _viewModel;
    }
// [NEW-END]
    // שלב ב': כאן תתווסף דריסת OnAppearing()
}
```

#### הקוד המלא של `<ScreenName>.xaml.cs`

```csharp
// Complete assembled Code-Behind file
```

## 6. חיווט לפרויקט, מעבדת ניסויים ו-Checkpoint

### חיווט לפרויקט (Explicit wiring)

- `dotnet add package ...` (if a package is added)
- `Extensions/MauiAppBuilderExtensions.cs` / `AppShell.xaml.cs` / `Platforms/Android/AndroidManifest.xml` (using `// [NEW-START]` / `// [NEW-END]` around new lines)

### מה קורה אם אשנה את הערכים? (מעבדת ניסויים)

| פרמטר וערך נוכחי | הגדלת הערך / שינוי חלופי | הקטנת הערך / השפעה על המסך |
| :--- | :--- | :--- |
| `<ConstantOrSetting>` | <observable effect> | <observable effect> |

### Checkpoint

> [!TIP]
> <One prediction, explanation, or small student-owned extension.>

### Verify

- <Focused expected behavior, test, build, or validation command.>

## Reflection and next step

- **Decision:** <a real architectural trade-off in this project>
- **Question:** <why this layer/layout/command owns the behavior>
- **Small challenge:** <a safe extension with a clear verification criterion>

## Sources

- <official documentation used for a high-friction API or control>
```

For chapters without visual UI, omit the snapshot sections and use a focused test or state-transition table as evidence instead.
