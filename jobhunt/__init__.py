#!/usr/bin/env python3
"""
Job Hunt Module - Automated job hunting, interview prep, and outreach.

Features:
- Job scraping from LinkedIn, Indeed, Glassdoor
- Resume tailoring with LLM
- Application form automation
- Interview scheduling and prep
- Email outreach (cold emails, follow-ups, thank you notes)
- Application tracking

Usage:
    from jobhunt import JobScraper, ResumeTailor, JobHuntDB
    from jobhunt import EmailComposer, InterviewTracker
"""

from .models import (
    JobListing,
    JobSource,
    Resume,
    Contact,
    Application,
    ApplicationStatus,
    Interview,
    InterviewType,
    InterviewStatus,
    Email,
    EmailType,
    EmailStatus,
    CalendarEvent,
)
from .database import JobHuntDB
from .scraper import JobScraper
from .resume_tailor import ResumeTailor

try:
    from .form_filler import FormFiller
except ImportError:
    FormFiller = None

try:
    from .emailer import EmailComposer, EmailSender
except ImportError:
    EmailComposer = None
    EmailSender = None

try:
    from .interviews import InterviewPrep, InterviewScheduler, InterviewTracker
except ImportError:
    InterviewTracker = None

__all__ = [
    # Models
    "JobListing",
    "JobSource",
    "Resume",
    "Contact",
    "Application",
    "ApplicationStatus",
    "Interview",
    "InterviewType",
    "InterviewStatus",
    "Email",
    "EmailType",
    "EmailStatus",
    "CalendarEvent",
    # Core
    "JobHuntDB",
    "JobScraper",
    "ResumeTailor",
    "FormFiller",
    # Email
    "EmailComposer",
    "EmailSender",
    # Interviews
    "InterviewPrep",
    "InterviewScheduler",
    "InterviewTracker",
]
