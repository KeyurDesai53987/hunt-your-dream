#!/usr/bin/env python3
"""
Job Hunt Module - Data models for job searching, interviews, and outreach.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional
import uuid


class ApplicationStatus(Enum):
    SAVED = "saved"
    TAILORED = "tailored"
    APPLIED = "applied"
    REJECTED = "rejected"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    WITHDRAWN = "withdrawn"


class JobSource(Enum):
    LINKEDIN = "linkedin"
    INDEED = "indeed"
    GLASSDOOR = "glassdoor"
    DIRECT = "direct"
    REFERRAL = "referral"
    OTHER = "other"


class InterviewType(Enum):
    PHONE_SCREEN = "phone_screen"
    TECHNICAL = "technical"
    BEHAVIORAL = "behavioral"
    HR_ROUND = "hr_round"
    FINAL_ROUND = "final_round"
    ONSITE = "onsite"
    ASSESSMENT = "assessment"
    OTHER = "other"


class InterviewStatus(Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class EmailType(Enum):
    COLD_OUTREACH = "cold_outreach"
    FOLLOW_UP = "follow_up"
    THANK_YOU = "thank_you"
    APPLICATION = "application"
    INTERVIEW_CONFIRM = "interview_confirm"
    INTERVIEW_REMINDER = "interview_reminder"
    REJECTION_RESPONSE = "rejection_response"
    OFFER_NEGOTIATION = "offer_negotiation"
    OTHER = "other"


class EmailStatus(Enum):
    DRAFT = "draft"
    SENT = "sent"
    REPLIED = "replied"
    BOUNCED = "bounced"
    FAILED = "failed"


@dataclass
class JobListing:
    id: str
    title: str
    company: str
    location: str
    url: str
    source: JobSource
    description: str = ""
    requirements: list[str] = field(default_factory=list)
    salary: Optional[str] = None
    salary_range: Optional[str] = None
    posted_date: Optional[str] = None
    scraped_at: datetime = field(default_factory=datetime.now)
    benefits: str = ""
    culture_notes: str = ""
    
    @classmethod
    def from_dict(cls, data: dict) -> "JobListing":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            title=data.get("title", ""),
            company=data.get("company", ""),
            location=data.get("location", ""),
            url=data.get("url", ""),
            source=JobSource(data.get("source", "direct")),
            description=data.get("description", ""),
            requirements=data.get("requirements", []),
            salary=data.get("salary"),
            salary_range=data.get("salary_range"),
            posted_date=data.get("posted_date"),
            benefits=data.get("benefits", ""),
            culture_notes=data.get("culture_notes", ""),
        )
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "url": self.url,
            "source": self.source.value,
            "description": self.description,
            "requirements": self.requirements,
            "salary": self.salary,
            "salary_range": self.salary_range,
            "posted_date": self.posted_date,
            "benefits": self.benefits,
            "culture_notes": self.culture_notes,
        }


@dataclass
class Resume:
    name: str
    email: str
    phone: str
    location: str
    summary: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""
    experience: list[dict] = field(default_factory=list)
    education: list[dict] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    projects: list[dict] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    
    @classmethod
    def from_dict(cls, data: dict) -> "Resume":
        return cls(
            name=data.get("name", ""),
            email=data.get("email", ""),
            phone=data.get("phone", ""),
            location=data.get("location", ""),
            summary=data.get("summary", ""),
            linkedin_url=data.get("linkedin_url", ""),
            github_url=data.get("github_url", ""),
            portfolio_url=data.get("portfolio_url", ""),
            experience=data.get("experience", []),
            education=data.get("education", []),
            skills=data.get("skills", []),
            projects=data.get("projects", []),
            certifications=data.get("certifications", []),
            languages=data.get("languages", []),
        )
    
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "location": self.location,
            "summary": self.summary,
            "linkedin_url": self.linkedin_url,
            "github_url": self.github_url,
            "portfolio_url": self.portfolio_url,
            "experience": self.experience,
            "education": self.education,
            "skills": self.skills,
            "projects": self.projects,
            "certifications": self.certifications,
            "languages": self.languages,
        }


@dataclass
class Contact:
    id: str
    name: str
    email: str
    title: str = ""
    company: str = ""
    linkedin_url: str = ""
    phone: str = ""
    notes: str = ""
    source: str = ""
    met_at: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    @classmethod
    def from_dict(cls, data: dict) -> "Contact":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            name=data.get("name", ""),
            email=data.get("email", ""),
            title=data.get("title", ""),
            company=data.get("company", ""),
            linkedin_url=data.get("linkedin_url", ""),
            phone=data.get("phone", ""),
            notes=data.get("notes", ""),
            source=data.get("source", ""),
            met_at=data.get("met_at"),
        )
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "title": self.title,
            "company": self.company,
            "linkedin_url": self.linkedin_url,
            "phone": self.phone,
            "notes": self.notes,
            "source": self.source,
            "met_at": self.met_at,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


@dataclass
class Interview:
    id: str
    application_id: str
    interview_type: InterviewType
    scheduled_at: datetime
    duration_minutes: int = 60
    status: InterviewStatus = InterviewStatus.SCHEDULED
    interviewer_names: list[str] = field(default_factory=list)
    interviewer_titles: list[str] = field(default_factory=list)
    location: str = ""
    meeting_link: str = ""
    notes: str = ""
    questions_asked: list[str] = field(default_factory=list)
    answers_provided: list[str] = field(default_factory=list)
    feedback: str = ""
    rating: int = 0
    follow_up_items: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    @classmethod
    def from_dict(cls, data: dict) -> "Interview":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            application_id=data.get("application_id", ""),
            interview_type=InterviewType(data.get("interview_type", "other")),
            scheduled_at=datetime.fromisoformat(data["scheduled_at"]) if data.get("scheduled_at") else datetime.now(),
            duration_minutes=data.get("duration_minutes", 60),
            status=InterviewStatus(data.get("status", "scheduled")),
            interviewer_names=data.get("interviewer_names", []),
            interviewer_titles=data.get("interviewer_titles", []),
            location=data.get("location", ""),
            meeting_link=data.get("meeting_link", ""),
            notes=data.get("notes", ""),
            questions_asked=data.get("questions_asked", []),
            answers_provided=data.get("answers_provided", []),
            feedback=data.get("feedback", ""),
            rating=data.get("rating", 0),
            follow_up_items=data.get("follow_up_items", []),
        )
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "application_id": self.application_id,
            "interview_type": self.interview_type.value,
            "scheduled_at": self.scheduled_at.isoformat(),
            "duration_minutes": self.duration_minutes,
            "status": self.status.value,
            "interviewer_names": self.interviewer_names,
            "interviewer_titles": self.interviewer_titles,
            "location": self.location,
            "meeting_link": self.meeting_link,
            "notes": self.notes,
            "questions_asked": self.questions_asked,
            "answers_provided": self.answers_provided,
            "feedback": self.feedback,
            "rating": self.rating,
            "follow_up_items": self.follow_up_items,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass
class Email:
    id: str
    recipient_email: str
    email_type: EmailType
    subject: str
    body: str
    recipient_name: str = ""
    status: EmailStatus = EmailStatus.DRAFT
    application_id: Optional[str] = None
    contact_id: Optional[str] = None
    job_id: Optional[str] = None
    sent_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None
    scheduled_for: Optional[datetime] = None
    thread_id: str = ""
    attachments: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    
    @classmethod
    def from_dict(cls, data: dict) -> "Email":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            recipient_email=data.get("recipient_email", ""),
            recipient_name=data.get("recipient_name", ""),
            email_type=EmailType(data.get("email_type", "other")),
            subject=data.get("subject", ""),
            body=data.get("body", ""),
            status=EmailStatus(data.get("status", "draft")),
            application_id=data.get("application_id"),
            contact_id=data.get("contact_id"),
            job_id=data.get("job_id"),
            sent_at=datetime.fromisoformat(data["sent_at"]) if data.get("sent_at") else None,
            replied_at=datetime.fromisoformat(data["replied_at"]) if data.get("replied_at") else None,
            scheduled_for=datetime.fromisoformat(data["scheduled_for"]) if data.get("scheduled_for") else None,
            thread_id=data.get("thread_id", ""),
            attachments=data.get("attachments", []),
        )
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "recipient_email": self.recipient_email,
            "recipient_name": self.recipient_name,
            "email_type": self.email_type.value,
            "subject": self.subject,
            "body": self.body,
            "status": self.status.value,
            "application_id": self.application_id,
            "contact_id": self.contact_id,
            "job_id": self.job_id,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "replied_at": self.replied_at.isoformat() if self.replied_at else None,
            "scheduled_for": self.scheduled_for.isoformat() if self.scheduled_for else None,
            "thread_id": self.thread_id,
            "attachments": self.attachments,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class CalendarEvent:
    id: str
    title: str
    start_time: datetime
    description: str = ""
    event_type: str = "other"
    end_time: Optional[datetime] = None
    location: str = ""
    meeting_link: str = ""
    reminder_minutes: int = 15
    application_id: Optional[str] = None
    interview_id: Optional[str] = None
    email_id: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    @classmethod
    def from_dict(cls, data: dict) -> "CalendarEvent":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            title=data.get("title", ""),
            description=data.get("description", ""),
            event_type=data.get("event_type", "other"),
            start_time=datetime.fromisoformat(data["start_time"]) if data.get("start_time") else datetime.now(),
            end_time=datetime.fromisoformat(data["end_time"]) if data.get("end_time") else None,
            location=data.get("location", ""),
            meeting_link=data.get("meeting_link", ""),
            reminder_minutes=data.get("reminder_minutes", 15),
            application_id=data.get("application_id"),
            interview_id=data.get("interview_id"),
            email_id=data.get("email_id"),
        )
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "event_type": self.event_type,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "location": self.location,
            "meeting_link": self.meeting_link,
            "reminder_minutes": self.reminder_minutes,
            "application_id": self.application_id,
            "interview_id": self.interview_id,
            "email_id": self.email_id,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class Application:
    id: str
    job: JobListing
    status: ApplicationStatus
    tailored_resume_path: Optional[str] = None
    cover_letter_path: Optional[str] = None
    applied_at: Optional[datetime] = None
    notes: str = ""
    follow_up_date: Optional[datetime] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    priority: int = 1
    salary_expected: Optional[str] = None
    salary_offered: Optional[str] = None
    start_date: Optional[str] = None
    reasons_to_accept: list[str] = field(default_factory=list)
    reasons_to_reject: list[str] = field(default_factory=list)
    
    def days_since_applied(self) -> int:
        if self.applied_at:
            return (datetime.now() - self.applied_at).days
        return 0
