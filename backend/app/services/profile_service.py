import base64
import json
from pathlib import Path
import tempfile
from typing import Optional

from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.config import settings
from app.models import CandidateProfile


# Strictly grounded in https://rameshvtrk.framer.ai (verified live)
VERIFIED_PORTFOLIO_FACTS = """
Candidate: Ramesh Krishna V
Email: rameshkrishna062@gmail.com
Portfolio: https://rameshvtrk.framer.ai
LinkedIn: https://www.linkedin.com/in/rameshkrishna062/
Behance: https://www.behance.net/rameshkris53fb
Experience: 3+ years in UI/UX and Product Design (20+ clients, 15+ projects completed, 5000+ hours designing)
Preferred Cities: Bangalore / Bengaluru, Chennai (Full-time)
Expected Compensation: ₹6.5–8 LPA

Verified Work History (from portfolio):
1. SYNERGOS — UI/UX Designer (2024 – Present): Designing scalable digital solutions across web and mobile platforms; conducting user research, creating wireframes, crafting high-fidelity UI, and collaborating closely with developers.
2. DIGI9 — UI/UX Designer (2023 – 2024): Designed mobile apps, dashboards, and websites; collaborated with cross-functional teams; end-to-end design from user flows and wireframes to interactive prototypes.
3. RecruitNXT — UX Designer Internship: Supported user research, wireframes, and visual design for recruitment-based platforms.

Verified Education & Training:
- DesignBoat UI/UX School — UI/UX Design Program (user-centered design, wireframing, prototyping, user research, usability testing)
- SRM TRP Engineering College, Trichy — BE Mechanical Engineering (2019–2022)
- J.J. College of Engineering and Technology — Diploma, Mechanical Engineering (2012–2015)

Verified Tools (from portfolio):
Figma, Framer, Adobe Photoshop, Adobe Illustrator, Adobe XD, Balsamiq

Verified Portfolio Projects:
- Online Course Dashboard (LMS Dashboard, 2 months): Progress tracking, course analytics, scheduling, visual hierarchy.
- Job Finding Apps (Mobile App, 2 months): Job discovery, filters, user flows, interactive prototypes for UI/UX & tech roles.
- Manufacturing Engineering Website Presentation (2025, Web Design, 2 months): B2B industrial storytelling, IA, conversion flow.
- UX Case Study — Handmade Haven (Web/Mobile Marketplace, 6 months): Artisan discovery, integrated marketplace, user research.
""".strip()


DEFAULT_PROFILES = [
    {
        "profile_code": "PROFILE_01",
        "profile_name": "PROFILE 01: UI/UX PRODUCT DESIGNER",
        "target_role_focus": "UI/UX Designer, Product Designer, UX Designer, UX/UI Product Designer, Senior UI/UX Designer (3+ yrs)",
        "verified_summary": (
            "UI/UX & Product Designer with 3+ years of experience across web applications, mobile apps, "
            "SaaS dashboards, and responsive websites (SYNERGOS, DIGI9, RecruitNXT). Skilled in user research, "
            "information architecture, wireframing, high-fidelity UI, design systems, and interactive prototyping "
            "using Figma, Framer, Adobe XD, Illustrator, Photoshop, and Balsamiq."
        ),
        "skills": [
            "UI Design",
            "UX Research",
            "Product Design",
            "Wireframing & Prototyping",
            "Dashboard & SaaS Design",
            "Mobile App Design",
            "Web Design",
            "Design Systems & Branding",
            "Information Architecture",
            "Usability Testing",
            "Developer Handoff",
        ],
        "tools": ["Figma", "Framer", "Adobe XD", "Adobe Photoshop", "Adobe Illustrator", "Balsamiq"],
        "experience_years": 3.0,
        "source_of_truth_notes": (
            "Grounded in verified portfolio (https://rameshvtrk.framer.ai). Upload your Profile 01 PDF resume "
            "to attach it directly to Gmail drafts and enrich matching with full PDF text."
        ),
    },
    {
        "profile_code": "PROFILE_02",
        "profile_name": "PROFILE 02: AI PRODUCT DESIGNER",
        "target_role_focus": "AI Product Designer, AI UX Designer, Product Designer (AI/SaaS Workflows)",
        "verified_summary": (
            "Product & UI/UX Designer (3+ years at SYNERGOS, DIGI9, RecruitNXT) targeting AI Product Designer and "
            "AI UX Designer roles. Grounded in end-to-end SaaS dashboard UX, complex workflow simplification, user research, "
            "and rapid interactive prototyping. Note: Upload your dedicated Profile 02 AI Product Designer PDF resume "
            "so AI-specific projects from your resume are included verbatim without inventing any credentials."
        ),
        "skills": [
            "Product Design",
            "Complex Workflow & Dashboard UX",
            "UX Research & Journey Mapping",
            "Interactive Prototyping",
            "Design Systems",
            "SaaS Product Architecture",
            "User Flows & IA",
            "Cross-functional Developer Collaboration",
        ],
        "tools": ["Figma", "Framer", "Adobe XD", "Adobe Photoshop", "Adobe Illustrator", "Balsamiq"],
        "experience_years": 3.0,
        "source_of_truth_notes": (
            "Initialized from verified portfolio (https://rameshvtrk.framer.ai) with zero invented AI credentials. "
            "Upload your dedicated Profile 02 AI Product Designer PDF resume in Settings -> Candidate Profiles."
        ),
    },
]


def ensure_default_profiles(db: Session) -> list[CandidateProfile]:
    profiles: list[CandidateProfile] = []
    for item in DEFAULT_PROFILES:
        existing = (
            db.query(CandidateProfile)
            .filter(CandidateProfile.profile_code == item["profile_code"])
            .first()
        )
        if not existing:
            existing = CandidateProfile(
                profile_code=item["profile_code"],
                profile_name=item["profile_name"],
                target_role_focus=item["target_role_focus"],
                resume_text=VERIFIED_PORTFOLIO_FACTS,
                verified_summary=item["verified_summary"],
                skills_json=json.dumps(item["skills"]),
                tools_json=json.dumps(item["tools"]),
                experience_years=item["experience_years"],
                portfolio_url=settings.candidate_portfolio,
                source_of_truth_notes=item["source_of_truth_notes"],
            )
            db.add(existing)
            db.commit()
            db.refresh(existing)
        profiles.append(existing)
    return profiles


def extract_text_from_resume_file(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()
        if not text:
            raise ValueError("Uploaded PDF contains no extractable text (it may be scanned image-only).")
        return text
    if suffix in (".txt", ".md"):
        return file_path.read_text(encoding="utf-8", errors="replace").strip()
    raise ValueError(f"Unsupported resume format '{suffix}'. Please upload PDF, TXT, or MD.")


def save_uploaded_resume(
    db: Session,
    profile_code: str,
    original_filename: str,
    content: bytes,
) -> CandidateProfile:
    profile = db.query(CandidateProfile).filter(CandidateProfile.profile_code == profile_code).first()
    if not profile:
        raise ValueError(f"Unknown profile_code: {profile_code}")

    safe_name = Path(original_filename).name.replace(" ", "_")
    target_dir = Path(settings.resume_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    saved_path = target_dir / f"{profile_code}_{safe_name}"
    saved_path.write_bytes(content)

    extracted = extract_text_from_resume_file(saved_path)
    profile.resume_filename = saved_path.name
    profile.resume_path = str(saved_path)
    profile.resume_content_b64 = base64.b64encode(content).decode("ascii")
    profile.resume_text = f"{extracted}\n\n---\nVerified Portfolio ({settings.candidate_portfolio}):\n{VERIFIED_PORTFOLIO_FACTS}"
    profile.source_of_truth_notes = f"Loaded from uploaded resume '{saved_path.name}' + verified portfolio."
    db.commit()
    db.refresh(profile)
    return profile


def get_resume_bytes_and_name(profile: CandidateProfile | None) -> tuple[bytes | None, str | None]:
    if not profile:
        return None, None
    if profile.resume_content_b64:
        return base64.b64decode(profile.resume_content_b64.encode("ascii")), profile.resume_filename or f"{profile.profile_code}.pdf"
    if profile.resume_path:
        p = Path(profile.resume_path)
        if p.exists() and p.is_file():
            return p.read_bytes(), profile.resume_filename or p.name
    return None, None
