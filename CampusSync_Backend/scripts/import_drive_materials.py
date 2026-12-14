"""Import the shared Google Drive study folder into the CampusSync materials catalog.

The archive is downloaded by the project maintainer from the shared Drive folder.
This script stores normal-sized files locally and records the very large slide deck
as an external Drive resource so that it stays available without bloating deploys.
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import zipfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = Path.home() / "Downloads" / "Study Materials-20261213T114151Z-1-001.zip"
DATA_DIR = ROOT / "data" / "materials"
FILES_DIR = DATA_DIR / "files"
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/1dWGtgnHXktwbpyI6r0IYMjXee8NxLZZo"
GIANT_SLIDE_URL = "https://docs.google.com/presentation/d/1kXT3d-kbt2ZLbi2Sq2itbM1I6XH7FjOv/edit"


def stable_id(source_path: str) -> str:
    return hashlib.sha256(source_path.encode("utf-8", errors="replace")).hexdigest()[:16]


def unit_number(path: str) -> int | None:
    match = re.search(r"unit\s*(\d+)", path, re.IGNORECASE)
    if match:
        return int(match.group(1))
    roman = re.search(r"Unit[- ]+(IV|III|II|I)(?:[- ]|/)", path, re.IGNORECASE)
    if roman:
        return {"I": 1, "II": 2, "III": 3, "IV": 4}[roman.group(1).upper()]
    return None


def course_resource(source_path: str) -> dict:
    name = PurePosixPath(source_path).name
    lower = source_path.lower()
    unit = unit_number(source_path)
    stem = PurePosixPath(name).stem

    if "/basic of engineering/" in lower:
        course_code, course_name = "ES26105", "Basics of Engineering"
        if "syllabus" in lower or "sllyabus" in lower:
            kind, title = "syllabus", "Basics of Engineering · Course syllabus"
        elif "question bank" in lower or "questions bank" in lower or "revision" in lower:
            kind = "question_bank"
            title = "Basics of Engineering · Exam revision question bank" if "revision" in lower else "Basics of Engineering · Question bank · Units 1–3"
        elif name.lower().endswith(".pptx"):
            kind = "lecture_slides"
            title = f"Unit {unit} · Lecture slides" if unit else stem
            if unit == 1:
                title = "Unit 1 · The Connected World: Communication, Networks & Computing"
            if unit == 2:
                title = "Unit 2 · Power, Circuits and the Electrical World"
        else:
            kind = "study_notes"
            title = f"Unit {unit} · Study notes" if unit else stem
            if unit == 3:
                title = "Unit 3 · Materials, Manufacturing and Machines · Study notes"
                if "unit  3" in lower:
                    title = "Unit 3 · Materials, Machines & Manufacturing · Additional notes"
            if unit == 1:
                title = "Unit 1 · The Connected World · Study notes"
            if unit == 2:
                title = "Unit 2 · Power, Circuits and the Electrical World · Study notes"
            if unit == 4:
                title = "Unit 4 · Study material"
        return {"course_code": course_code, "course_name": course_name, "unit": unit, "resource_type": kind, "title": title}

    if "/program for engineering/" in lower or "/pfe lab practical/" in lower:
        course_code, course_name = "ES26104", "Programming for Engineers"
        if "/pfe lab practical/" in lower:
            kind = "practical_assignment"
            span = re.search(r"(\d+)\s*[-–]\s*(\d+)", stem)
            title = f"Practical assignments · Items {span.group(1)}–{span.group(2)}" if span else "Programming for Engineers · Practical assignment"
            return {"course_code": course_code, "course_name": course_name, "unit": None, "resource_type": kind, "title": title}
        if "syllabus" in lower:
            kind, title = "syllabus", "Programming for Engineers · Course syllabus"
        elif "assignment" in lower:
            kind = "assignment"
            assignment_number = re.search(r"assng[-_ ]?(\d+)", name, re.IGNORECASE)
            title = f"Assignment {assignment_number.group(1)} · Python for Engineers" if assignment_number else stem.replace("_", " ").replace("-", " ").title()
            if "review" in lower or "sample" in lower:
                title = "Assignment 1 · Review and sample"
        elif name.lower().endswith(".xlsx"):
            kind, title = "supplementary_spreadsheet", "Unit 1 · Supplementary course spreadsheet"
        else:
            kind = "lecture_slides"
            if "unit 2 + study note" in lower:
                title = "Unit 2 · Power, Circuits and the Electrical World"
            elif re.search(r"t-3-(\d+)", name, re.IGNORECASE):
                part = re.search(r"t-3-(\d+)", name, re.IGNORECASE).group(1)
                title = f"Unit 3 · Lecture {part}"
            elif "unit-2-" in name.lower():
                part = re.search(r"unit-2-(\d+)", name, re.IGNORECASE).group(1)
                title = f"Unit 2 · Lecture {part}"
            elif "some slides are missing" in lower:
                title = "Unit 5 · Sets and dictionaries"
            else:
                part = re.search(r"part[- ]?(\d+)", name, re.IGNORECASE)
                title = f"Unit {unit} · Part {part.group(1)}" if part else (f"Unit {unit} · Lecture slides" if unit else stem)
        return {"course_code": course_code, "course_name": course_name, "unit": unit, "resource_type": kind, "title": title}

    if "/iks/" in lower:
        course_code, course_name = "ES26107", "Indian Knowledge Systems"
        kind = "study_notes"
        title = stem.replace("_", " ").replace("-", " ").strip()
        title = re.sub(r"\s+", " ", title)
        if "introductory note" in lower:
            title = "Unit 1 · Introductory lecture notes"
        elif "ancient indian universities" in lower:
            title = "Unit 1 · Ancient Indian Universities"
        elif "introduction to vedas" in lower:
            title = "Unit 1 · Introduction to the Vedas"
        elif "sanskrit language" in lower:
            title = "Unit 1 · Sanskrit Language"
        elif "arts, literature" in lower:
            title = "Unit 2 · Arts, Literature, Culture and Scholars"
        elif "unit 3" in lower:
            title = "Unit 3 · IKS Section 1"
        return {"course_code": course_code, "course_name": course_name, "unit": unit, "resource_type": kind, "title": title}

    if "/linear algebra/" in lower:
        course_code, course_name = "ES26101", "Linear Algebra"
        if "paper pattern" in lower or "sllyabus" in lower:
            return None  # Exam resource, classified separately below.
        kind = "lecture_slides" if name.lower().endswith(".pptx") else "study_notes"
        title = f"Unit {unit} · Lecture slides" if name.lower().endswith(".pptx") else f"Unit {unit} · Study notes"
        if unit == 4:
            title = "Unit 4 · Lecture 1 · Linear Transformations: Introduction"
        return {"course_code": course_code, "course_name": course_name, "unit": unit, "resource_type": kind, "title": title}

    return None


def classify(source_path: str) -> dict:
    lower = source_path.lower()
    name = PurePosixPath(source_path).name
    stem = PurePosixPath(name).stem
    if "first year btech syllabus" in lower:
        return {"section": "program", "resource_type": "program_syllabus", "title": "FY B.Tech · Complete syllabus · A.Y. 2026–27", "description": "Program-wide syllabus PDF. Course-by-course topics are also available in the structured syllabus browser."}
    if "scholarship scheme" in lower:
        return {"section": "opportunities", "resource_type": "scholarship_directory", "title": "Government and private scholarship directory", "description": "Source guide listing schemes, eligibility criteria, deadlines and application portals."}
    if "time table mid sem exam" in lower:
        if name.lower().endswith(".xlsx"):
            return {"section": "exams", "resource_type": "exam_schedule_source", "title": "FY B.Tech · Mid-semester schedule · Semester I", "description": "Coursewise schedule for Bibwewadi and Kondhwa campuses, A.Y. 2026–27."}
        return {"section": "exams", "resource_type": "exam_instructions", "title": "Offline ESE written examination · Student checklist", "description": "Institute instructions for reporting, identification, answer sheets, exam hall conduct and submission."}
    if "question paper for mid sem" in lower:
        return {"section": "exams", "resource_type": "past_papers", "title": "Past mid-semester papers · Linear Algebra and Programming for Engineers", "description": "Compilation of previous question papers for exam practice."}
    if "linear algebra/linear algebra sllyabus" in lower:
        return {"section": "exams", "resource_type": "paper_pattern", "course_code": "ES26101", "course_name": "Linear Algebra", "title": "Linear Algebra · Mid-semester paper pattern", "description": "Paper pattern document for FY Linear Algebra mid-semester assessment."}
    if "edi project" in lower:
        return {"section": "exams", "resource_type": "assessment_notice", "title": "Engineering Design & Innovation · Mid-semester assessment notice", "description": "Course assessment notice issued for November 2026; retained as a past assessment reference."}

    course = course_resource(source_path)
    if course:
        course.update({"section": "study", "description": ""})
        if course["resource_type"] == "lecture_slides" and course.get("course_code") == "ES26104" and course.get("unit") == 5:
            course["description"] = "The source folder notes that slides 1, 2, 3 and 7 are missing from this lecture set."
        return course
    return {"section": "study", "resource_type": "supplementary", "title": stem, "description": "Course resource from the shared Drive folder."}


def scholarships() -> dict:
    government_portal = "https://scholarships.gov.in/"
    aicte_portal = "https://www.aicte-india.org/"
    gov_items = [
        ("Special Scholarship Scheme for Students of UTs of J&K and Ladakh", "Domicile of Jammu & Kashmir or Ladakh; passed Class 12 through JKBOSE or a CBSE school in the region; family income up to ₹8 lakh per year.", "2026-10-31", government_portal),
        ("Post Matric Scholarship", "For eligible SC, ST, OBC, VJNT, SBC, minority or EBC students; scheme-specific rules apply.", "2026-10-31", government_portal),
        ("Post Matric Scholarship for Students with Disabilities", "For eligible students with disabilities; scheme-specific rules apply.", "2026-10-31", government_portal),
        ("Central Sector Scheme of Scholarships for College and University Students", "Eligibility as stated by the responsible department and scheme guidelines.", "2026-10-31", government_portal),
        ("Prime Minister’s Scholarship Scheme · Ministry of Railways", "Eligibility as stated by the responsible department and scheme guidelines.", "2026-10-31", government_portal),
        ("AICTE Swanath Scholarship Scheme", "Orphan students; children of parents who died due to COVID-19; wards of martyred armed or paramilitary forces; or students whose parent has critical illness or disability above 80%. Family income up to ₹8 lakh.", "2026-10-31", aicte_portal),
        ("AICTE Pragati Scholarship", "Female Indian nationals; family income up to ₹8 lakh per year.", "2026-10-31", aicte_portal),
        ("AICTE Saksham Scholarship", "Students with benchmark disability of at least 40%; family income up to ₹8 lakh per year.", "2026-10-31", aicte_portal),
        ("Financial Assistance for Wards of Beedi, Cine, IOMC and LSDM Workers", "Eligibility as stated by the responsible department and scheme guidelines.", "2026-10-31", government_portal),
        ("Merit Cum Means Scholarship", "For specified minority communities; at least 50% marks; family income up to ₹2.5 lakh per year.", "2026-10-31", government_portal),
        ("Prime Minister’s Scholarship for CAPFs and Assam Rifles", "Eligibility as stated by the responsible department and scheme guidelines.", "2026-10-31", government_portal),
    ]
    private_items = [
        ("Tata Capital Pankh Scholarship Programme 2026–27", "The source document does not provide eligibility criteria, a deadline or an application portal.", None, None, None),
        ("SDEF India Scholarship Programme 2026–27", "First-year professional undergraduate students, including B.Tech/BE; merit based; family income up to ₹12 lakh.", "2026-11-30", "Up to ₹50,000 per year", "https://b4s.in/tme/SDEF1"),
        ("Dr Rajendra Prasad Scholarship Programme 2026–27", "Class 10 passed in 2026 or Class 12 passed in 2025/26; at least 65%; family income up to ₹8 lakh.", "2026-11-30", None, "https://www.buddy4study.com/"),
        ("Mahindra Saarthi Abhiyaan 2026–27", "Female students in Class 11/12, undergraduate or postgraduate study who are daughters or wards of truck drivers.", "2026-11-30", "₹10,000", "https://b4s.in/tme/MHSA4"),
        ("Indic AI Scholarship Programme 2026–27", "Students with disabilities and a valid UDID, including eligible Class 11/12 or undergraduate students preparing for specified entrance exams.", "2026-11-30", None, "https://b4s.in/tme/IASP3"),
        ("Parivartan ECSS Programme 2026–27", "Students in Classes 1–12, diploma/ITI/polytechnic, undergraduate or postgraduate study; EWS; at least 55%; family income up to ₹2.5 lakh.", "2026-12-15", None, "https://b4s.in/tme/HDFC63"),
        ("Vahani Scholarship 2026", "Class 12 students with at least 85% in Class 10; family income below ₹3 lakh.", "2026-11-01", "Tuition, laptop and travel support as described in the source", None),
        ("ONGC Merit Scholarship 2026–27", "Eligible engineering, MBBS, MBA and other students from SC/ST/OBC and EWS categories.", "2026-11-30", "₹48,000", "https://ongcscholar.org/"),
        ("Saksham Scholarship 2026–27 · Mahindra Finance", "School and higher-education students; family income up to ₹5 lakh.", "2026-11-30", "₹5,000–₹20,000", "https://saksham.synergieinsights.in/"),
    ]
    items = []
    for title, eligibility, deadline, url in gov_items:
        items.append({"title": title, "provider_type": "Government", "eligibility": eligibility, "deadline": deadline, "award": None, "portal_url": url, "portal_label": "Scholarships portal" if url == government_portal else "AICTE"})
    for title, eligibility, deadline, award, url in private_items:
        items.append({"title": title, "provider_type": "Private / other", "eligibility": eligibility, "deadline": deadline, "award": award, "portal_url": url, "portal_label": "Application portal" if url else None})
    return {
        "title": "Scholarship opportunities · 2026–27",
        "source_note": "Details and deadlines are transcribed from the supplied directory. Deadlines may have passed; confirm current availability, eligibility and dates with the official scheme before applying.",
        "items": items,
    }


def main() -> None:
    if not ARCHIVE.exists():
        raise SystemExit(f"Drive archive not found: {ARCHIVE}")
    FILES_DIR.mkdir(parents=True, exist_ok=True)
    resources: list[dict] = []
    skipped: list[dict] = []
    with zipfile.ZipFile(ARCHIVE) as archive:
        for info in archive.infolist():
            if info.is_dir() or not info.filename.lower().startswith("study materials/"):
                continue
            source_path = info.filename
            if PurePosixPath(source_path).is_absolute() or ".." in PurePosixPath(source_path).parts:
                raise ValueError(f"Unsafe archive path: {source_path}")
            if source_path.lower().endswith("/unit 1/untitled spreadsheet.xlsx"):
                skipped.append({"source_path": source_path, "reason": "The source worksheet is blank and contains no material to read."})
                continue
            meta = classify(source_path)
            if not meta:
                skipped.append({"source_path": source_path, "reason": "Empty source workbook; it contains no populated cells."})
                continue
            extension = PurePosixPath(source_path).suffix.lower()
            material_id = stable_id(source_path)
            local_file = f"{material_id}{extension}"
            # Keep any single source larger than 100 MB external; this is the
            # known 177 MB Basics of Engineering deck and avoids shipping it in
            # every web deployment.
            external = info.file_size > 100_000_000
            if external:
                meta["title"] = "Unit 1 · The Connected World · Full lecture slide deck"
                meta["description"] = "This 177 MB PowerPoint is kept in Google Drive to avoid a very large app download. Open it in Google Slides."
                meta["external_url"] = GIANT_SLIDE_URL
                local_file_value = None
                generated_copy = FILES_DIR / local_file
                if generated_copy.exists() and generated_copy.parent.resolve() == FILES_DIR.resolve():
                    generated_copy.unlink()
            else:
                target = FILES_DIR / local_file
                if not target.exists():
                    data = archive.read(info)
                    if len(data) != info.file_size:
                        raise ValueError(f"Unexpected size for {source_path}")
                    target.write_bytes(data)
                local_file_value = local_file
            content_type = mimetypes.guess_type(source_path)[0] or "application/octet-stream"
            resources.append({
                "id": material_id,
                **meta,
                "academic_year": "2026-27",
                "file_name": local_file_value,
                "file_size": info.file_size,
                "mime_type": content_type,
                "source_path": source_path,
                "source_url": meta.get("external_url") or DRIVE_FOLDER_URL,
                "available_locally": not external,
            })

    resources.sort(key=lambda item: (item["section"], item.get("course_name", ""), item.get("unit") or 0, item["title"].casefold()))
    (DATA_DIR / "resources.json").write_text(json.dumps({"source_folder": DRIVE_FOLDER_URL, "academic_year": "2026-27", "items": resources}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    scholarship_data = scholarships()
    scholarship_source = next(item for item in resources if item["resource_type"] == "scholarship_directory")
    scholarship_data["source_resource_id"] = scholarship_source["id"]
    (DATA_DIR / "scholarships.json").write_text(json.dumps(scholarship_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    exam_source = next(item for item in resources if item["resource_type"] == "exam_schedule_source")
    instruction_source = next(item for item in resources if item["resource_type"] == "exam_instructions")
    guide = {
        "source_note": "This checklist is summarized from the supplied offline ESE written-exam notice. Confirm that it applies to your exam and follow the latest notice from your institute.",
        "schedule_resource_id": exam_source["id"],
        "instructions_resource_id": instruction_source["id"],
        "schedule": [
            {"course_name": "Linear Algebra", "course_code": "ES26101", "date": "2026-11-18", "start_time": "11:00", "end_time": "13:00", "module": 1, "status": "Past"},
            {"course_name": "Calculus", "course_code": "ES26201", "date": "2026-11-18", "start_time": "15:00", "end_time": "17:00", "module": 2, "status": "Past"},
            {"course_name": "Basics of Engineering", "course_code": "ES26105", "date": "2026-11-19", "start_time": "11:00", "end_time": "13:00", "module": 1, "status": "Past"},
            {"course_name": "Engineering Robotics", "course_code": "ES26205", "date": "2026-11-19", "start_time": "15:00", "end_time": "17:00", "module": 2, "status": "Past"},
            {"course_name": "Programming for Engineers", "course_code": "ES26104", "date": "2026-11-23", "start_time": "11:00", "end_time": "13:00", "module": 1, "status": "Past"},
            {"course_name": "Programming for Engineers", "course_code": "ES26104", "date": "2026-11-23", "start_time": "15:00", "end_time": "17:00", "module": 2, "status": "Past"},
        ],
        "checklist": [
            {"group": "Before you enter", "items": ["Reach the exam hall 30 minutes before the start time.", "Check the seating arrangement for your room, bench and bench side; go directly to the hall.", "Carry your institute ID card. If unavailable, take a government-authorized photo ID.", "Switch off your phone and keep it, along with other electronics, in your bag outside the hall."]},
            {"group": "At your desk", "items": ["Fill in all requested details on the answer sheet, including PRN, year, class, subject code and subject name.", "Write your PRN on the question paper only; use one answer-sheet page for rough work.", "Sign the attendance sheet and Junior Supervisor report; obtain invigilator signatures on answer sheets and supplements."]},
            {"group": "During and after the exam", "items": ["Entry is not allowed after the first 30 minutes; students may not leave during the first 30 minutes or final 10 minutes.", "Do not carry or use unauthorized notes, books, calculators, phones, smart devices, audio devices or other material; do not communicate without permission or record exam material.", "In the final 10 minutes, tie supplements and record their total on the main sheet.", "Hand your answer sheet to the invigilator before leaving the hall."]},
        ],
    }
    (DATA_DIR / "exam_guide.json").write_text(json.dumps(guide, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "import_report.json").write_text(json.dumps({"archive": ARCHIVE.name, "imported_resources": len(resources), "skipped": skipped}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Cataloged {len(resources)} resources; skipped {len(skipped)} blank source file(s).")
    print(f"Local files: {sum(item['available_locally'] for item in resources)}")
    print(f"External Drive links: {sum(not item['available_locally'] for item in resources)}")


if __name__ == "__main__":
    main()
