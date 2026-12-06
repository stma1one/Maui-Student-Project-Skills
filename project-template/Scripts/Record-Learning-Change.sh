#!/usr/bin/env bash
set -euo pipefail

VERTICAL_SLICE_COMPLETED=false
SLICE_FILES=""
POSITIONAL=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --vertical-slice-completed)
            VERTICAL_SLICE_COMPLETED=true
            shift
            ;;
        --slice-files)
            SLICE_FILES="${2:-}"
            shift 2
            ;;
        *)
            POSITIONAL+=("$1")
            shift
            ;;
    esac
done

TITLE="${POSITIONAL[0]:-}"
WHAT_CHANGED="${POSITIONAL[1]:-}"
WHY="${POSITIONAL[2]:-}"
CONCEPT="${POSITIONAL[3]:-}"
BATON_STAGE="${POSITIONAL[4]:-CODE_LEARNING_REVIEWER}"
OWNERSHIP_SPLIT="${POSITIONAL[5]:-Student implemented core logic; Agent scaffolded structure}"
VERIFICATION="${POSITIONAL[6]:-dotnet build; dotnet test}"
MICROSOFT_LEARN="${POSITIONAL[7]:-}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LEARNING_DIR="$ROOT/Learning"
BOOK="$LEARNING_DIR/MAUI-Learning-Book.md"

mkdir -p "$LEARNING_DIR"

if [ ! -f "$BOOK" ]; then
    cat << 'EOF' > "$BOOK"
# MAUI Learning Book

זהו ספר הלמידה המתעדכן (Append-only) של הפרויקט.
כל ההסברים נכתבים בעברית תוך שמירה על מזהי קוד (C#, XAML, .NET) באנגלית.

EOF
fi

LESSON_COUNT=$(grep -c -E "^# (שיעור|Lesson) " "$BOOK" 2>/dev/null || true)
NUMBER=$((LESSON_COUNT + 1))
DATE=$(date "+%Y-%m-%d %H:%M")

cat << EOF >> "$BOOK"

# שיעור $NUMBER – $TITLE

_תאריך: $DATE | שלב Baton: \`$BATON_STAGE\`_

## חלוקת אחריות (Ownership Split)
$OWNERSHIP_SPLIT

## מה השתנה בקוד?
$WHAT_CHANGED

## למה בחרנו בארכיטקטורה הזו?
$WHY

## מושג ה-.NET MAUI / C# שנלמד
$CONCEPT

## כיצד לאמת (Verification)

\`\`\`text
$VERIFICATION
\`\`\`

## תיעוד רשמי לקריאה נוספת (Microsoft Learn)
$MICROSOFT_LEARN

## שאלות בדיקה עצמית לתלמיד

1. האם אתה יכול להסביר במילים שלך את זרימת הנתונים בין השכבות ללא קריאת הקוד?
2. איזו שכבה אחראית על ה-State ואיזו שכבה אחראית על הלוגיקה או שמירת הנתונים?

EOF

echo -e "\033[0;32mשיעור למידה $NUMBER נוסף בהצלחה אל MAUI-Learning-Book.md.\033[0m"

if [ "$VERTICAL_SLICE_COMPLETED" = true ]; then
    SLICE_REF="Lesson $NUMBER - $TITLE ($DATE)"
    if [ -n "$SLICE_FILES" ]; then
        SLICE_REF="$SLICE_REF | Files: $SLICE_FILES"
    fi
    MASTERY_FILE="$LEARNING_DIR/Student-Mastery.md"
    if [ -f "$MASTERY_FILE" ]; then
        awk -v ref="$SLICE_REF" '
            /^First Vertical Slice Gate:[[:space:]]*Pending/ { print "First Vertical Slice Gate: Passed"; next }
            /^Verified Slice Reference:[[:space:]]*None/ { print "Verified Slice Reference: " ref; next }
            { print }
        ' "$MASTERY_FILE" > "$MASTERY_FILE.tmp" && mv "$MASTERY_FILE.tmp" "$MASTERY_FILE"
    fi
    PHASE_FILE="$LEARNING_DIR/Current-Phase.md"
    if [ -f "$PHASE_FILE" ]; then
        awk '
            /^First Vertical Slice Gate:[[:space:]]*Pending/ { print "First Vertical Slice Gate: Passed"; next }
            { print }
        ' "$PHASE_FILE" > "$PHASE_FILE.tmp" && mv "$PHASE_FILE.tmp" "$PHASE_FILE"
    fi
    echo -e "\033[0;36mFirst Vertical Slice Gate marked Passed ($SLICE_REF).\033[0m"
fi
