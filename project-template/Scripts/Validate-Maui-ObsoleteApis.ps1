param([string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference = "Stop"

$files = Get-ChildItem $ProjectRoot -Include "*.cs","*.xaml" -Recurse -File |
    Where-Object { $_.FullName -notmatch "[\\/](bin|obj|Scripts|\.git|\.vs)[\\/]" }

if (-not $files.Count) {
    Write-Host "No source files found." -ForegroundColor Red
    exit 2
}

$rules = @(
    @{
        Pattern = '(\bPage\.IsBusy\b|\bthis\.IsBusy\s*=|\bIsBusy\s*=\s*(true|false)\b|\bIsBusy\s*=\s*"\{Binding)'
        Name = 'Page.IsBusy / IsBusy'
        Replacement = 'Use ViewModel IsLoading property + ActivityIndicator in XAML'
        Source = 'https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10?view=net-maui-10.0'
    },
    @{
        Pattern = '\bDisplay(Alert|ActionSheet|Prompt)\s*\('
        Name = 'Synchronous-named DisplayAlert / DisplayActionSheet / DisplayPrompt'
        Replacement = 'Use DisplayAlertAsync, DisplayActionSheetAsync, or DisplayPromptAsync in .NET 10 MAUI'
        Source = 'https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10?view=net-maui-10.0'
    },
    @{
        Pattern = '\b(FadeTo|ScaleTo|TranslateTo|RotateTo|RelRotateTo|RelScaleTo)\s*\('
        Name = 'Legacy non-Async Animation API (FadeTo/ScaleTo/TranslateTo/RotateTo)'
        Replacement = 'Use FadeToAsync, ScaleToAsync, TranslateToAsync, or RotateToAsync'
        Source = 'https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10?view=net-maui-10.0'
    },
    @{
        Pattern = '(<\s*ListView\b|\bnew\s+ListView\b|<\s*TableView\b|\bnew\s+TableView\b)'
        Name = 'ListView / TableView'
        Replacement = 'Use CollectionView or VerticalStackLayout with BindableLayout'
        Source = 'https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10?view=net-maui-10.0'
    },
    @{
        Pattern = '\bMessagingCenter\b'
        Name = 'MessagingCenter (Obsolete)'
        Replacement = 'Use direct ViewModel/Service coordination, C# events, or WeakReferenceMessenger (CommunityToolkit.Mvvm.Messaging)'
        Source = 'https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10?view=net-maui-10.0'
    },
    @{
        Pattern = '\bDevice\.(BeginInvokeOnMainThread|StartTimer)\b'
        Name = 'Device.BeginInvokeOnMainThread / Device.StartTimer (Obsolete)'
        Replacement = 'Use MainThread.BeginInvokeOnMainThread or IDispatcher'
        Source = 'https://learn.microsoft.com/en-us/dotnet/maui/platform-integration/appmodel/main-thread'
    },
    @{
        Pattern = '(\[ObservableProperty\]|\[RelayCommand\]|\[NotifyCanExecuteChangedFor|\[NotifyPropertyChangedFor|:\s*ObservableObject\b|:\s*ObservableValidator\b)'
        Name = 'MVVM source generators / base classes ([ObservableProperty], [RelayCommand], ObservableObject)'
        Replacement = 'Use explicit Vanilla C# INotifyPropertyChanged properties and ICommand/Command in K12 projects'
        Source = 'MAUI Specialist Guardrails - Vanilla C# MVVM Policy'
    },
    @{
        Pattern = '\bnew\s+Client\s*\([^)]*vertexai\s*:\s*true'
        Name = 'Google.GenAI Client with vertexai: true on mobile MAUI'
        Replacement = 'Use new Client(apiKey: apiKey) with Gemini Developer API on .NET MAUI Android/iOS (Vertex AI ADC is not supported on mobile devices)'
        Source = 'https://googleapis.github.io/dotnet-genai/'
    },
    @{
        Pattern = '(\.Wait\s*\(|GetAwaiter\s*\(\s*\)\s*\.\s*GetResult\s*\(|Async\s*\([^)]*\)\s*\.Result\b|\b[A-Za-z0-9_]*[Tt]ask\w*\.Result\b)'
        Name = 'Blocking async (.Wait() / GetAwaiter().GetResult() / *Async().Result / task.Result)'
        Replacement = 'Await the task instead (async/await + IsLoading); if a rare non-UI case is truly required, mark the line with: // maui-validator: allow-blocking-async'
        Source = 'MAUI Specialist Guardrails - never block the UI thread'
        AllowComment = 'maui-validator: allow-blocking-async'
    },
    @{
        Pattern = '(AIzaSy[A-Za-z0-9_-]{33}|sk-proj-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{20,})'
        Name = 'Hardcoded AI Provider API Key in source file'
        Replacement = 'Load the API key from SecureStorage, user settings, or an uncommitted local configuration file'
        Source = 'https://learn.microsoft.com/en-us/dotnet/ai/microsoft-extensions-ai'
    }
)

$found = $false

foreach ($rule in $rules) {
    $allowComment = $rule['AllowComment']
    foreach ($file in $files) {
        $matches = Select-String -Path $file.FullName -Pattern $rule.Pattern
        if ($allowComment) {
            $matches = $matches | Where-Object { $_.Line -notmatch [regex]::Escape($allowComment) }
        }
        foreach ($match in $matches) {
            $found = $true
            Write-Host "[REVIEW] $($rule.Name) -> $($file.FullName):$($match.LineNumber)" -ForegroundColor Yellow
            Write-Host "  Replacement: $($rule.Replacement)"
            Write-Host "  Reference:   $($rule.Source)"
        }
    }
}

function Test-IsStrictDebugMsBuildCondition([string]$Cond) {
    if ([string]::IsNullOrWhiteSpace($Cond)) { return $false }
    $trimmed = $Cond.Trim()
    if ($trimmed -match '(?i)\bOr\b' -or $trimmed -match '(?i)Release') {
        return $false
    }
    # Permit negative checks against TargetFramework (e.g. '$(TargetFramework)' != 'net10.0') to avoid linking DevFlow to non-device test runners
    $hasDebugEq = ($trimmed -match "(?i)['`"]?\$\(Configuration\)['`"]?\s*==\s*['`"]Debug['`"]")
    $hasDebugNeq = ($trimmed -match "(?i)['`"]?\$\(Configuration\)['`"]?\s*!=\s*['`"]Debug['`"]")
    return ($hasDebugEq -and -not $hasDebugNeq)
}

function Test-HasNegatedOrWiderMsBuildCondition([string]$Cond) {
    if ([string]::IsNullOrWhiteSpace($Cond)) { return $false }
    if ($Cond -match '(?i)\bOr\b' -or $Cond -match '(?i)Release') { return $true }
    # Only flag != if it is checking Configuration != Debug (which would activate on Release)
    if ($Cond -match "(?i)['`"]?\$\(Configuration\)['`"]?\s*!=\s*['`"]Debug['`"]") { return $true }
    return $false
}

function Test-IsStrictDebugPreprocessorExpr([string]$Expr) {
    $clean = [regex]::Replace($Expr, '//.*$|/\*.*?\*/', '').Trim()
    if ([string]::IsNullOrWhiteSpace($clean)) { return $false }
    if ($clean -match '!' -or $clean -match '\bRELEASE\b' -or $clean -match '\bfalse\b' -or $clean -match '\b0\b') {
        return $false
    }
    # Must explicitly require DEBUG to be present as a defined constant
    return ($clean -match '\bDEBUG\b')
}

# Check Microsoft.Maui.DevFlow Debug-only isolation (.csproj and MauiProgram.cs)
$csprojFiles = Get-ChildItem -Path $ProjectRoot -Recurse -Filter "*.csproj" -File |
    Where-Object { $_.FullName -notmatch "[\\/](bin|obj|\.git|\.vs)[\\/]" }

foreach ($csproj in $csprojFiles) {
    $xmlText = Get-Content -LiteralPath $csproj.FullName -Raw
    if ($xmlText -match 'Microsoft\.Maui\.DevFlow') {
        try {
            [xml]$xmlDoc = $xmlText
            $pkgNodes = $xmlDoc.SelectNodes("//*[local-name()='PackageReference' and contains(@Include, 'Microsoft.Maui.DevFlow')]")
            if (-not $pkgNodes -or $pkgNodes.Count -eq 0) {
                $found = $true
                Write-Host "[RELEASE LEAK] $($csproj.FullName): Microsoft.Maui.DevFlow reference must be a Debug-conditioned PackageReference (`Condition=`"'`$(Configuration)' == 'Debug'`"`)." -ForegroundColor Red
            }
            foreach ($node in $pkgNodes) {
                $itemCond = if ($node.Attributes["Condition"]) { $node.Attributes["Condition"].Value } else { "" }
                $parentCond = if ($node.ParentNode -and $node.ParentNode.Attributes -and $node.ParentNode.Attributes["Condition"]) { $node.ParentNode.Attributes["Condition"].Value } else { "" }
                $validDebug = ((Test-IsStrictDebugMsBuildCondition $itemCond) -or (Test-IsStrictDebugMsBuildCondition $parentCond)) `
                    -and (-not (Test-HasNegatedOrWiderMsBuildCondition $itemCond)) `
                    -and (-not (Test-HasNegatedOrWiderMsBuildCondition $parentCond))
                if (-not $validDebug) {
                    $found = $true
                    Write-Host "[RELEASE LEAK] $($csproj.FullName): Microsoft.Maui.DevFlow.Agent PackageReference must be strictly conditioned on Debug (`Condition=`"'`$(Configuration)' == 'Debug'`"`)." -ForegroundColor Red
                }
            }
        } catch {
            $found = $true
            Write-Host "[RELEASE LEAK] $($csproj.FullName): Could not verify strict Debug-only Condition on Microsoft.Maui.DevFlow.Agent." -ForegroundColor Red
        }
    }
}

$mauiProgramFiles = Get-ChildItem -Path $ProjectRoot -Recurse -Filter "MauiProgram.cs" -File |
    Where-Object { $_.FullName -notmatch "[\\/](bin|obj|\.git|\.vs)[\\/]" }

foreach ($mp in $mauiProgramFiles) {
    $mpLines = Get-Content -LiteralPath $mp.FullName
    $ifStack = New-Object System.Collections.Generic.List[bool]
    for ($i = 0; $i -lt $mpLines.Count; $i++) {
        $trimmed = $mpLines[$i].Trim()
        if ($trimmed -match '^#if\s+(.*)$') {
            $isDbg = Test-IsStrictDebugPreprocessorExpr $Matches[1]
            $ifStack.Add($isDbg)
            continue
        } elseif ($trimmed -match '^#(else|elif)\b') {
            if ($ifStack.Count -gt 0) {
                $ifStack[$ifStack.Count - 1] = $false
            }
            continue
        } elseif ($trimmed -match '^#endif\b') {
            if ($ifStack.Count -gt 0) {
                $ifStack.RemoveAt($ifStack.Count - 1)
            }
            continue
        }

        $codeNoComment = [regex]::Replace($trimmed, '//.*$', '')
        if ($codeNoComment -match 'AddMauiDevFlowAgent\s*\(' -or $codeNoComment -match '\busing\s+Microsoft\.Maui\.DevFlow') {
            $inStrictDebug = $ifStack.Contains($true)
            if (-not $inStrictDebug) {
                $found = $true
                Write-Host "[RELEASE LEAK] $($mp.FullName):$($i + 1) Microsoft.Maui.DevFlow usage (using / AddMauiDevFlowAgent()) must be wrapped strictly inside `#if DEBUG ... #endif`." -ForegroundColor Red
            }
        }
    }
}

function Test-StudentMasteredSetPropertyRef([string]$Root) {
    $masteryPath = Join-Path $Root "Learning\Student-Mastery.md"
    if (-not (Test-Path -LiteralPath $masteryPath)) {
        return $false
    }
    $content = Get-Content -LiteralPath $masteryPath -Raw
    if ([string]::IsNullOrWhiteSpace($content)) {
        return $false
    }

    foreach ($rawLine in ($content -split "\r?\n")) {
        $line = $rawLine.Trim()
        if ($line -notmatch '(?i)^-?\s*Needs practice:' -and
            $line -match '(?i)(\bSetProperty\b|\bref\b)' -and
            $line -match '(?i)(Routine eligibility:\s*Yes|\bApproved\b|\bMastered\b)') {
            return $true
        }
    }

    $sections = [regex]::Split($content, '(?m)^###\s+')
    foreach ($sec in $sections) {
        if ([string]::IsNullOrWhiteSpace($sec)) { continue }
        $secLines = $sec -split "\r?\n"
        $header = $secLines[0].Trim()
        $body = ($secLines | Select-Object -Skip 1) -join "`n"

        $routineYes = $body -match '(?im)^-?\s*Routine eligibility:\s*Yes\b'
        $levelOk = $body -match '(?im)^-?\s*Level:\s*(Understands|Can work independently)\b'
        $hasRefEvidence = $false
        foreach ($bLine in ($body -split "\r?\n")) {
            if ($bLine -match '(?i)^-?\s*(Theory evidence|Applied coding evidence):' -and
                $bLine -notmatch '(?i):\s*None\s*$' -and
                $bLine -match '(?i)(\bSetProperty\b|\bref\b)') {
                $hasRefEvidence = $true
            }
        }

        if ($header -match '(?i)\b(SetProperty|ref)\b') {
            if ($routineYes -or $levelOk) { return $true }
        } elseif ($header -match '(?i)^(Properties|INotifyPropertyChanged)\b') {
            if ($routineYes -or ($levelOk -and $hasRefEvidence)) { return $true }
        }
    }
    return $false
}

# Soft pedagogical check for SetProperty(ref ...) in ViewModels only (skips Views/, Controls/, Platforms/)
$resolvedRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path.TrimEnd('\', '/')
$refMastered = Test-StudentMasteredSetPropertyRef $ProjectRoot

if (-not $refMastered) {
    $vmFiles = $files | Where-Object {
        if ($_.Extension -ne ".cs") { return $false }
        $rel = $_.FullName.Substring($resolvedRoot.Length).TrimStart('\', '/') -replace '\\', '/'
        if ($rel -match '(^|/)(Views|Controls|Platforms)/') { return $false }
        return ($rel -match '(^|/)ViewModels/' -or $_.Name -match 'ViewModel\.cs$')
    }

    foreach ($vmFile in $vmFiles) {
        $relDisplay = $vmFile.FullName.Substring($resolvedRoot.Length).TrimStart('\', '/') -replace '\\', '/'
        $vmLines = Get-Content -LiteralPath $vmFile.FullName
        for ($i = 0; $i -lt $vmLines.Count; $i++) {
            $codeNoComment = [regex]::Replace($vmLines[$i], '//.*$', '')
            if ($codeNoComment -match '\bSetProperty\s*(?:<[^>]+>)?\s*\(\s*ref\b') {
                Write-Host "[PEDAGOGICAL WARNING] ${relDisplay}:$($i + 1) - SetProperty(ref...) detected." -ForegroundColor Cyan
                Write-Host "Notice: 'ref' and 'SetProperty' concept is not yet recorded as mastered in Learning/Student-Mastery.md."
                Write-Host "Suggestion: Keep as-is or replace with explicit 3-line setter."
            }
        }
    }
}

# Check AndroidManifest.xml for INTERNET permission when AI SDKs are referenced
$usesAiSdk = $false
foreach ($csproj in $csprojFiles) {
    $xmlText = Get-Content -LiteralPath $csproj.FullName -Raw
    if ($xmlText -match 'Google\.GenAI|Microsoft\.Extensions\.AI|Include\s*=\s*"(OpenAI|Anthropic|OllamaSharp)"') {
        $usesAiSdk = $true
        break
    }
}
if ($usesAiSdk) {
    $manifests = Get-ChildItem -Path $ProjectRoot -Recurse -Filter "AndroidManifest.xml" -File -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "[\\/](bin|obj|\.git|\.vs)[\\/]" }
    foreach ($mf in $manifests) {
        $mfText = Get-Content -LiteralPath $mf.FullName -Raw
        if ($mfText -notmatch 'android\.permission\.INTERNET') {
            $found = $true
            Write-Host "[REVIEW] Missing android.permission.INTERNET -> $($mf.FullName)" -ForegroundColor Yellow
            Write-Host "  Replacement: Add <uses-permission android:name=`"android.permission.INTERNET`" /> to AndroidManifest.xml for AI API calls"
            Write-Host "  Reference:   https://learn.microsoft.com/en-us/dotnet/ai/microsoft-extensions-ai"
        }
    }
}

# Check Microsoft.Maui.Controls.Maps setup (.UseMauiMaps() in MauiProgram.cs and com.google.android.geo.API_KEY in AndroidManifest.xml)
$usesMauiMaps = $false
foreach ($csproj in $csprojFiles) {
    $xmlText = Get-Content -LiteralPath $csproj.FullName -Raw
    if ($xmlText -match 'Microsoft\.Maui\.Controls\.Maps') {
        $usesMauiMaps = $true
        break
    }
}
if ($usesMauiMaps) {
    foreach ($mp in $mauiProgramFiles) {
        $mpRaw = Get-Content -LiteralPath $mp.FullName -Raw
        if ($mpRaw -notmatch '\bUseMauiMaps\s*\(') {
            $found = $true
            Write-Host "[REVIEW] Missing .UseMauiMaps() in MauiProgram.cs -> $($mp.FullName)" -ForegroundColor Yellow
            Write-Host "  Replacement: Chain .UseMauiMaps() onto MauiAppBuilder in CreateMauiApp()"
            Write-Host "  Reference:   https://learn.microsoft.com/en-us/dotnet/maui/user-interface/controls/map?view=net-maui-10.0"
        }
    }
    $manifests = Get-ChildItem -Path $ProjectRoot -Recurse -Filter "AndroidManifest.xml" -File -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "[\\/](bin|obj|\.git|\.vs)[\\/]" }
    foreach ($mf in $manifests) {
        $mfText = Get-Content -LiteralPath $mf.FullName -Raw
        if ($mfText -notmatch 'com\.google\.android\.geo\.API_KEY') {
            $found = $true
            Write-Host "[REVIEW] Missing com.google.android.geo.API_KEY in AndroidManifest.xml -> $($mf.FullName)" -ForegroundColor Yellow
            Write-Host "  Replacement: Add <meta-data android:name=`"com.google.android.geo.API_KEY`" android:value=`"YOUR_API_KEY`" /> inside <application>"
            Write-Host "  Reference:   https://developers.google.com/maps/documentation/android-sdk/get-api-key?hl=he"
        }
    }
}

if ($found) {
    Write-Host "RESULT: CHECK REQUIRED" -ForegroundColor Yellow
    exit 1
}

Write-Host "RESULT: PASS" -ForegroundColor Green
exit 0
