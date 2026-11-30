import math
from pathlib import Path
import pandas as pd


def calculate_attendance_plan(attended: int, total: int, target_pct: float = 75.0) -> dict:
    if total <= 0:
        return {
            "current_pct": 0.0,
            "status": "No Data",
            "tone": "warn",
            "classes_needed": 0,
            "safe_bunks": 0,
            "summary": "Enter conducted classes to compute attendance status.",
        }

    current_pct = (attended / total) * 100.0
    target_ratio = target_pct / 100.0

    if current_pct < target_pct:
        if target_ratio >= 1.0:
            classes_needed = 0
        else:
            raw_needed = (target_ratio * total - attended) / (1.0 - target_ratio)
            classes_needed = max(0, math.ceil(raw_needed))
        return {
            "current_pct": round(current_pct, 2),
            "status": "At Risk",
            "tone": "alert",
            "classes_needed": classes_needed,
            "safe_bunks": 0,
            "summary": f"Attend the next {classes_needed} consecutive classes to reach {target_pct:.0f}%.",
        }

    safe_bunks = max(0, math.floor((attended / target_ratio) - total))
    tone = "good" if current_pct >= target_pct + 5 else "warn"
    status = "Safe Zone" if tone == "good" else "Borderline Safe"
    return {
        "current_pct": round(current_pct, 2),
        "status": status,
        "tone": tone,
        "classes_needed": 0,
        "safe_bunks": safe_bunks,
        "summary": f"You can miss up to {safe_bunks} upcoming classes and still stay at or above {target_pct:.0f}%.",
    }


def score_student_risk(attendance_pct: float, internal_marks: float, max_internal: float = 30.0) -> dict:
    marks_pct = (internal_marks / max_internal) * 100.0 if max_internal > 0 else 0.0
    risk_score = 0
    reasons = []

    if attendance_pct < 75.0:
        risk_score += 55
        reasons.append("Attendance below 75%")
    elif attendance_pct < 80.0:
        risk_score += 25
        reasons.append("Attendance near threshold")

    if marks_pct < 50.0:
        risk_score += 45
        reasons.append("Internal score below 50%")
    elif marks_pct < 65.0:
        risk_score += 20
        reasons.append("Moderate internal score")

    risk_score = min(100, risk_score)
    if risk_score >= 60:
        level = "High Risk"
    elif risk_score >= 25:
        level = "Moderate"
    else:
        level = "Low Risk"

    return {
        "risk_score": risk_score,
        "risk_level": level,
        "reasons": ", ".join(reasons) if reasons else "Strong standing",
    }


def detect_timetable_clashes(df: pd.DataFrame) -> pd.DataFrame:
    required = {"Day", "Slot", "Room", "Faculty", "Batch"}
    if df.empty or not required.issubset(set(df.columns)):
        return pd.DataFrame()

    clashes = []
    records = df.to_dict(orient="records")
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            a, b = records[i], records[j]
            if str(a["Day"]).strip().lower() == str(b["Day"]).strip().lower() and str(a["Slot"]).strip().lower() == str(b["Slot"]).strip().lower():
                conflict_types = []
                if str(a["Room"]).strip().lower() == str(b["Room"]).strip().lower():
                    conflict_types.append(f"Room ({a['Room']})")
                if str(a["Faculty"]).strip().lower() == str(b["Faculty"]).strip().lower():
                    conflict_types.append(f"Faculty ({a['Faculty']})")
                if str(a["Batch"]).strip().lower() == str(b["Batch"]).strip().lower():
                    conflict_types.append(f"Batch ({a['Batch']})")
                if conflict_types:
                    clashes.append(
                        {
                            "Day": a["Day"],
                            "Slot": a["Slot"],
                            "Conflict": " & ".join(conflict_types),
                            "Entry A": f"{a.get('Course', '')} ({a['Batch']})",
                            "Entry B": f"{b.get('Course', '')} ({b['Batch']})",
                        }
                    )
    return pd.DataFrame(clashes)


def validate_academic_csv(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    expected_cols = ["Roll_No", "Student_Name", "Course", "Attended", "Total_Classes", "Internal_Marks"]
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        err_df = pd.DataFrame([{"Row": 0, "Issue": f"Missing required columns: {', '.join(missing)}"}])
        return pd.DataFrame(), err_df

    valid_rows = []
    errors = []

    for idx, row in df.iterrows():
        row_num = idx + 2
        row_issues = []

        if pd.isna(row["Roll_No"]) or not str(row["Roll_No"]).strip():
            row_issues.append("Empty Roll_No")
        if pd.isna(row["Student_Name"]) or not str(row["Student_Name"]).strip():
            row_issues.append("Empty Student_Name")

        try:
            attended = float(row["Attended"])
            total = float(row["Total_Classes"])
            marks = float(row["Internal_Marks"])
            if total <= 0 or attended < 0 or attended > total:
                row_issues.append("Invalid Attended/Total_Classes ratio")
            if marks < 0 or marks > 30:
                row_issues.append("Internal_Marks must be between 0 and 30")
        except (ValueError, TypeError):
            row_issues.append("Non-numeric values in Attended, Total_Classes, or Internal_Marks")

        if row_issues:
            errors.append({"Row": row_num, "Roll_No": row.get("Roll_No", ""), "Issue": "; ".join(row_issues)})
        else:
            record = row.to_dict()
            att_pct = (float(row["Attended"]) / float(row["Total_Classes"])) * 100.0
            risk = score_student_risk(att_pct, float(row["Internal_Marks"]))
            record["Attendance_Pct"] = round(att_pct, 2)
            record["Risk_Level"] = risk["risk_level"]
            record["Risk_Score"] = risk["risk_score"]
            valid_rows.append(record)

    return pd.DataFrame(valid_rows), pd.DataFrame(errors)


def load_campus_knowledge(folder: str = "campus-info") -> str:
    base = Path(folder)
    if not base.exists() or not base.is_dir():
        return ""
    chunks = []
    for file in sorted(base.iterdir()):
        if file.is_file() and file.suffix.lower() in {".txt", ".md", ".csv", ".json"}:
            try:
                content = file.read_text(encoding="utf-8", errors="ignore").strip()
                if content:
                    chunks.append(f"[{file.name}]\n{content[:2500]}")
            except Exception:
                continue
    return "\n\n".join(chunks)


def answer_campus_query(query: str, student_context: dict, model_module=None) -> str:
    if model_module and hasattr(model_module, "generate_campus_response"):
        try:
            return model_module.generate_campus_response(query)
        except Exception:
            pass

    q = query.lower()
    knowledge = load_campus_knowledge("campus-info")

    if "attend" in q or "75" in q or "bunk" in q or "shortage" in q:
        plan = calculate_attendance_plan(
            student_context.get("attended_classes", 68),
            student_context.get("total_classes", 80),
            75.0,
        )
        return (
            f"Current Attendance: {plan['current_pct']}% ({plan['status']}). "
            f"{plan['summary']} Minimum institutional requirement is 75%."
        )

    if "cgpa" in q or "sgpa" in q or "marks" in q or "exam" in q:
        return (
            f"Current CGPA: {student_context.get('cgpa', 8.72)}. "
            "Focus on internal assessments (30 marks) and practical lab evaluations to maintain an 8.5+ CGPA."
        )

    if knowledge:
        query_terms = [w for w in q.split() if len(w) > 3]
        best_lines = []
        for line in knowledge.splitlines():
            score = sum(1 for term in query_terms if term in line.lower())
            if score > 0:
                best_lines.append((score, line.strip()))
        best_lines.sort(key=lambda x: x[0], reverse=True)
        if best_lines:
            matched = "\n".join(line for _, line in best_lines[:4])
            return f"Matched Campus Records:\n{matched}"

    return (
        "I checked your academic metrics and campus-info directory. "
        "Ask about attendance recovery, safe bunks, timetable clashes, internal marks risk, or campus policies."
    )