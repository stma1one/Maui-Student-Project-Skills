# MAUI Learning-Book Chapter Template

Use this template as a structure, not as filler. Remove sections that do not help the current student, but never invent project facts to fill them. Write explanations in Hebrew while keeping code and technical identifiers in English.

**Pedagogical Rules (Non-Negotiable):**
- Always open with `## המטרה והזרימה` (what the user gets -> numbered step-by-step flow -> what we build in code).
- **4-Stage High-School Chapter Decomposition (Standard for Every Core Class / Feature):**
  1. **Visual Diagram First (איור / תרשים לפני קוד):** Present an annotated visual diagram of states, forces/coordinates, MVVM loop, binding anatomy, sequence flow, or JSON-to-UI mapping *before* showing code. When creating a new diagram, consult only the matching reference image in `references/examples/ref-01..07.png` (Lazy Loading).
  2. **Micro-Part Code Snippets + "שיקול עיצובי" Callouts:** Break each class/feature into small, logical micro-parts with concise inline Hebrew comments explaining *why* (not just *what*). Pair key decisions with a `> [!NOTE] שיקול עיצובי` callout explaining architectural trade-offs in high-school-friendly Hebrew.
  3. **Parameter Tuning Lab ("מה קורה אם אשנה את הערכים? — מעבדת ניסויים"):** Whenever a class, engine, or UI exposes tunable constants, speeds, thresholds, colors, sizes, or timeouts, include a concise 3-column table (`פרמטר וערך נוכחי` | `הגדלת הערך` | `הקטנת הערך`) so students can safely experiment and predict outcomes.
  4. **Complete Assembled File + Explicit Wiring + Verification:** After the micro-parts, show the **complete assembled file** (no `/* ... */` omissions for core files) so the student can verify or rebuild it end-to-end, followed by explicit wiring (`MauiAppBuilderExtensions`, `AppShell`, `AndroidManifest`, `dotnet add package`), `Verify`, and `Checkpoint`.
- **Explain Before Code & Dedicated Class Member Tables (Real C# Types Only):** Always introduce and explain new C#/XAML types, attributes, or patterns *before* showing the code block. Give every class its own dedicated member table (`### שדות, תכונות ופעולות ב-<ClassName>`) placed **above** its code block — never after code and never merged across multiple classes. Column 2 **MUST** state the **actual C# type** (`int`, `double`, `string`, `bool`, `DateTime`, `ICommand`, `Task`, `ObservableCollection<T>`, etc.) — **never** generic labels like `"Property"`, `"Field"`, or `"Method"`.
- **Diff Highlighting for Edits to Existing Files:** When showing edits to an existing file (such as `AppShell.xaml`, `MauiProgram.cs`, or a DI extension file), omit unchanged context with `// ... הושמט לצורך בהירות` and highlight **only** the newly added lines using `<mark>...</mark>` inside a print-safe `<pre>` block (never raw `// [+]` or `<!-- [+] -->` markers).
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

![HTML model of the completed screen](../Images/<ScreenName>-overview.png)

> This image is an HTML teaching model. The MAUI implementation is verified separately.

| Block | File and layer | Purpose | Evidence |
| --- | --- | --- | --- |
| <hero/list/action/state> | `<actual path>` | <why it belongs here> | <snapshot, test, or manual behavior> |

## Block 1 – <small, meaningful name>

### מושגים חדשים והסבר לפני הקוד (Explain before code)

<Explain every new type, attribute, interface, or pattern before showing the code block so the student understands why it exists.>

### איפה הקוד שייך ולמה (Where it belongs and why)

`<actual file path>` – <View, ViewModel, Model, or Service rationale>.

### שדות, תכונות ופעולות ב-`<ClassName>` (Class member table — ALWAYS above code, real C# types!)

| רכיב (`Member`) | טיפוס C# (`Type`) | תפקיד במחלקה |
| :--- | :--- | :--- |
| `<memberName>` | `<int / double / string / bool / ICommand / Task<T>>` | <brief Hebrew explanation of purpose> |

### תרשים מקדים (Visual diagram BEFORE code)

![<diagram description>](../Images/<DiagramName>.png)

### השינוי הקטן בקוד (Micro-part code snippet with Hebrew inline comments)

```csharp
// הערות קצרות בעברית המסבירות למה השורה קיימת ולא רק מה היא עושה
```

> [!NOTE]
> **שיקול עיצובי:** <Why this design/layer/constant was chosen over alternatives, explained for high-school students.>

### מה קורה אם אשנה את הערכים? (מעבדת ניסויים)

| פרמטר וערך נוכחי | הגדלת הערך | הקטנת הערך |
| :--- | :--- | :--- |
| `<ConstantName = value>` | <observable effect when increased> | <observable effect when decreased> |

### הקובץ המלא המורכב (`<FileName>`)

```csharp
// Full assembled file without '/* ... */' omissions so the student sees how all micro-parts connect
```

### חיווט לפרויקט (Explicit wiring)

- `dotnet add package ...` (if a package is added)
- `Extensions/MauiAppBuilderExtensions.cs` / `AppShell.xaml` / `Platforms/Android/AndroidManifest.xml` (only the relevant lines)

![Block 1 HTML model](../Images/<ScreenName>-block1-<name>.png)

### Checkpoint

> [!TIP]
> <One prediction, explanation, or small student-owned extension.>

### Verify

- <Focused expected behavior, test, build, or validation command.>

## Block 2 – <next small change>

<Repeat the same contract only for material blocks.>

## Reflection and next step

- **Decision:** <a real trade-off in this project>
- **Question:** <why this layer/layout/command owns the behavior>
- **Small challenge:** <a safe extension with a verification criterion>

## Sources

- <official documentation used for a high-friction API or code/control>
```

For chapters without visual UI, omit the snapshot sections and use a focused test or state-transition table as evidence instead.
