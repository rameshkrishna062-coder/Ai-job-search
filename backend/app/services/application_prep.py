import json
import uuid

from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.config import settings
from app.connectors.base import extract_linkedin_profile_id
from app.models import (
    AIMatchResult,
    ApplicationRecord,
    CandidateProfile,
    GmailDraft,
    JobPosting,
    LinkedInDMDraft,
    RecruiterContact,
)
from app.services.ai_matcher import analyze_job_match, get_active_gemini_key
from app.services.profile_service import ensure_default_profiles


def _generate_cover_letter(
    db: Session,
    job: JobPosting,
    profile: CandidateProfile,
    match: AIMatchResult,
) -> str:
    api_key = get_active_gemini_key(db)
    if api_key:
        try:
            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=18000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
            prompt = f"""Write a concise, genuine, tailored cover letter (180-240 words) for Ramesh Krishna applying for:
Role: {job.title}
Company: {job.company}
Location: {job.normalized_city}
Selected Profile: {profile.profile_name}
Match Reasoning: {match.reasoning}

STRICT TRUTH CONSTRAINT:
Use ONLY facts from the verified candidate profile below. Never invent any company, degree, tool, metric, or AI skill not present below.
Include portfolio URL: {settings.candidate_portfolio}

CANDIDATE PROFILE:
{profile.resume_text[:4500]}

JOB DESCRIPTION EXCERPT:
{job.description[:3000]}"""
            for model_name in (settings.gemini_model, "gemini-3.5-flash-lite"):
                try:
                    interaction = client.interactions.create(
                        model=model_name,
                        input=prompt,
                        store=False,
                        timeout=18.0,
                        automatic_continuation=False,
                    )
                    if interaction.output_text:
                        return interaction.output_text.strip()
                except Exception as exc:
                    if "429" in str(exc).lower() or "rate limit" in str(exc).lower():
                        continue
                    raise
        except Exception:
            pass

    return (
        f"Dear Hiring Team at {job.company},\n\n"
        f"I am excited to apply for the {job.title} position in {job.normalized_city}. "
        "I bring 3+ years of hands-on UI/UX and Product Design experience across web applications, "
        "mobile apps, SaaS dashboards, and responsive digital products.\n\n"
        "In my current role as UI/UX Designer at SYNERGOS (2024–Present) and previously at DIGI9 (2023–2024), "
        "I have delivered end-to-end product design—from user research, user flows, and wireframes to high-fidelity "
        "interactive prototypes in Figma and Framer, collaborating closely with engineers through implementation. "
        "My portfolio includes SaaS analytics dashboards (Online Course LMS Dashboard), mobile job discovery UX, "
        "and B2B web experiences.\n\n"
        f"Portfolio: {settings.candidate_portfolio}\n\n"
        "Thank you for your time and consideration.\n\n"
        "Best regards,\n"
        "Ramesh"
    )


def build_linkedin_dm_text(recruiter_name: str, job_title: str, company: str) -> str:
    greeting_name = recruiter_name.strip() if recruiter_name and recruiter_name.strip() else "Hiring Manager"
    return (
        f"Hi {greeting_name},\n\n"
        f"I came across the {job_title} opportunity at {company} and I'm interested in applying.\n\n"
        "I have 3+ years of experience in UI/UX and Product Design, working across web applications, "
        "mobile applications, dashboards and responsive digital products.\n\n"
        "I would love to explore this opportunity and understand how my experience could contribute to your team.\n\n"
        "I've attached my resume for your consideration.\n\n"
        f"Portfolio: {settings.candidate_portfolio}\n\n"
        "Thank you!\n\n"
        "Best regards,\n"
        "Ramesh"
    )


def build_hr_email_subject(job_title: str) -> str:
    return f"Application for {job_title} – Ramesh"


def build_hr_email_body(job_title: str, company: str) -> str:
    return (
        "Dear Hiring Team,\n\n"
        f"I came across your opening for the {job_title} position at {company} and would like to express my interest.\n\n"
        "I have 3+ years of experience in UI/UX and Product Design, with experience designing responsive websites, "
        "mobile applications, dashboards and digital products.\n\n"
        "I would appreciate the opportunity to discuss how my experience aligns with your requirements.\n\n"
        "Please find my resume attached.\n\n"
        f"Portfolio: {settings.candidate_portfolio}\n\n"
        "Thank you for your time and consideration.\n\n"
        "Best regards,\n"
        "Ramesh"
    )


def _infer_portal_type(source: str) -> str:
    s = (source or "").lower()
    if "linkedin" in s:
        return "linkedin_jobs"
    if "naukri" in s:
        return "naukri"
    if "company" in s:
        return "company_careers"
    return s.replace(" ", "_") or "other"


def prepare_application_package(db: Session, job_id: str) -> dict:
    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job:
        raise ValueError(f"Job '{job_id}' not found.")

    profiles = ensure_default_profiles(db)
    p_map = {p.profile_code: p for p in profiles}
    p1, p2 = p_map["PROFILE_01"], p_map["PROFILE_02"]

    match = db.query(AIMatchResult).filter(AIMatchResult.job_id == job.job_id).first()
    if not match:
        match = analyze_job_match(db, job, p1, p2)

    selected_profile = p_map.get(match.recommended_profile, p1)
    cover_letter = _generate_cover_letter(db, job, selected_profile, match)

    form_answers = {
        "full_name": settings.candidate_full_name,
        "email": settings.candidate_email,
        "portfolio_url": settings.candidate_portfolio,
        "linkedin_url": settings.candidate_linkedin,
        "years_of_experience": "3+ years in UI/UX and Product Design",
        "current_location_preference": f"{job.normalized_city} (Bangalore / Chennai)",
        "expected_ctc": f"₹{settings.expected_salary_lpa}",
        "employment_type": "Full-time",
        "primary_tools": "Figma, Framer, Adobe XD, Adobe Photoshop, Adobe Illustrator, Balsamiq",
        "why_good_fit": (
            f"3+ years designing web, mobile, and SaaS dashboard experiences at SYNERGOS and DIGI9, "
            f"matched to {job.title} ({match.best_score}/100 - {match.classification})."
        ),
    }

    app = db.query(ApplicationRecord).filter(ApplicationRecord.job_id == job.job_id).first()
    if not app:
        app = ApplicationRecord(job_id=job.job_id, selected_profile_code=selected_profile.profile_code)
        db.add(app)
    app.selected_profile_code = selected_profile.profile_code
    app.selected_resume_filename = selected_profile.resume_filename
    app.portal_type = _infer_portal_type(job.source)
    app.application_url = job.apply_url or job.original_url
    app.submission_mode = "assisted_ats" if job.source == "Company Careers" else "manual_handoff"
    app.cover_letter = cover_letter
    app.form_answers_json = json.dumps(form_answers, indent=2)
    if app.approval_status not in ("approved", "rejected"):
        app.approval_status = "pending"

    post = job.linkedin_post
    recruiter_name = (
        (post.poster_name if post and post.poster_name else None)
        or (job.recruiter_name or "").strip()
        or f"{job.company} Talent / Hiring Team"
    )
    li_url = (post.poster_profile_url if post and post.poster_profile_url else None) or job.recruiter_linkedin
    li_id = (post.poster_profile_id if post and post.poster_profile_id else None) or extract_linkedin_profile_id(li_url)
    role_type = post.poster_role_type if post else "Recruiter"
    designation = post.poster_designation if post else None

    rec_contact = db.query(RecruiterContact).filter(RecruiterContact.job_id == job.job_id).first()
    if not rec_contact:
        rec_contact = RecruiterContact(
            recruiter_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
            job_id=job.job_id,
            name=recruiter_name,
            company=job.company,
            job_title=job.title,
            role_type=role_type,
            designation=designation,
            email=job.recruiter_email,
            linkedin_url=li_url,
            public_profile_id=li_id,
            source=job.source,
            outreach_status="Identified",
        )
        db.add(rec_contact)
    else:
        rec_contact.name = recruiter_name
        rec_contact.role_type = role_type
        if designation:
            rec_contact.designation = designation
        if job.recruiter_email:
            rec_contact.email = job.recruiter_email
        if li_url:
            rec_contact.linkedin_url = li_url
            rec_contact.public_profile_id = li_id

    dm_text = build_linkedin_dm_text(recruiter_name, job.title, job.company)
    dm = db.query(LinkedInDMDraft).filter(LinkedInDMDraft.job_id == job.job_id).first()
    if not dm:
        dm = LinkedInDMDraft(
            job_id=job.job_id,
            recruiter_name=recruiter_name,
            company=job.company,
            linkedin_url=li_url,
            poster_profile_id=li_id,
            post_url=post.post_url if post else job.original_url,
            recommended_profile=selected_profile.profile_code,
            job_title=job.title,
            message_body=dm_text,
            approval_status="pending",
            status="Draft",
        )
        db.add(dm)
    else:
        dm.recruiter_name = recruiter_name
        dm.linkedin_url = li_url or dm.linkedin_url
        dm.poster_profile_id = li_id or dm.poster_profile_id
        dm.recommended_profile = selected_profile.profile_code
        dm.message_body = dm_text

    em_subject = build_hr_email_subject(job.title)
    em_body = build_hr_email_body(job.title, job.company)
    em = db.query(GmailDraft).filter(GmailDraft.job_id == job.job_id).first()
    if not em:
        em = GmailDraft(
            job_id=job.job_id,
            to_email=job.recruiter_email,
            subject=em_subject,
            body=em_body,
            resume_filename=selected_profile.resume_filename,
            approval_status="pending",
            status="Approval Pending" if job.recruiter_email else "Missing Recruiter Email",
        )
        db.add(em)
    else:
        em.to_email = job.recruiter_email or em.to_email
        em.subject = em_subject
        em.body = em_body
        em.resume_filename = selected_profile.resume_filename
        if em.status not in ("Approved & Sent", "Gmail Draft Saved"):
            em.status = "Approval Pending" if em.to_email else "Missing Recruiter Email"

    if job.status in ("New Job", "AI Analysed"):
        job.status = "Approval Pending"

    db.commit()
    db.refresh(app)
    db.refresh(dm)
    db.refresh(em)
    return {
        "job_id": job.job_id,
        "status": job.status,
        "selected_profile": selected_profile.profile_code,
        "match_score": match.best_score,
        "classification": match.classification,
        "application_approval_status": app.approval_status,
        "linkedin_dm_status": dm.status,
        "gmail_draft_status": em.status,
    }
