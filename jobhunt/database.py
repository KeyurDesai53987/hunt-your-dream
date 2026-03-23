#!/usr/bin/env python3
"""
Database module for job hunt application tracking.
"""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List
import json
import uuid

from .models import (
    JobListing, Resume, Application, ApplicationStatus, JobSource,
    Contact, Interview, InterviewType, InterviewStatus,
    Email, EmailType, EmailStatus, CalendarEvent
)


class JobHuntDB:
    def __init__(self, db_path: str = "~/.maya/jobhunt.db"):
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    location TEXT,
                    url TEXT,
                    source TEXT,
                    description TEXT,
                    requirements TEXT,
                    salary TEXT,
                    salary_range TEXT,
                    posted_date TEXT,
                    benefits TEXT,
                    culture_notes TEXT,
                    scraped_at TEXT
                );
                
                CREATE TABLE IF NOT EXISTS applications (
                    id TEXT PRIMARY KEY,
                    job_id TEXT,
                    status TEXT NOT NULL,
                    tailored_resume_path TEXT,
                    cover_letter_path TEXT,
                    applied_at TEXT,
                    notes TEXT,
                    follow_up_date TEXT,
                    contact_name TEXT,
                    contact_email TEXT,
                    priority INTEGER DEFAULT 1,
                    salary_expected TEXT,
                    salary_offered TEXT,
                    start_date TEXT,
                    reasons_to_accept TEXT,
                    reasons_to_reject TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (job_id) REFERENCES jobs(id)
                );
                
                CREATE TABLE IF NOT EXISTS contacts (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT,
                    title TEXT,
                    company TEXT,
                    linkedin_url TEXT,
                    phone TEXT,
                    notes TEXT,
                    source TEXT,
                    met_at TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS interviews (
                    id TEXT PRIMARY KEY,
                    application_id TEXT,
                    interview_type TEXT NOT NULL,
                    scheduled_at TEXT NOT NULL,
                    duration_minutes INTEGER DEFAULT 60,
                    status TEXT DEFAULT 'scheduled',
                    interviewer_names TEXT,
                    interviewer_titles TEXT,
                    location TEXT,
                    meeting_link TEXT,
                    notes TEXT,
                    questions_asked TEXT,
                    answers_provided TEXT,
                    feedback TEXT,
                    rating INTEGER DEFAULT 0,
                    follow_up_items TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (application_id) REFERENCES applications(id)
                );
                
                CREATE TABLE IF NOT EXISTS emails (
                    id TEXT PRIMARY KEY,
                    recipient_email TEXT NOT NULL,
                    recipient_name TEXT,
                    email_type TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    status TEXT DEFAULT 'draft',
                    application_id TEXT,
                    contact_id TEXT,
                    job_id TEXT,
                    sent_at TEXT,
                    replied_at TEXT,
                    scheduled_for TEXT,
                    thread_id TEXT,
                    attachments TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (application_id) REFERENCES applications(id),
                    FOREIGN KEY (contact_id) REFERENCES contacts(id)
                );
                
                CREATE TABLE IF NOT EXISTS calendar_events (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    description TEXT,
                    event_type TEXT DEFAULT 'other',
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    location TEXT,
                    meeting_link TEXT,
                    reminder_minutes INTEGER DEFAULT 15,
                    application_id TEXT,
                    interview_id TEXT,
                    email_id TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (application_id) REFERENCES applications(id),
                    FOREIGN KEY (interview_id) REFERENCES interviews(id),
                    FOREIGN KEY (email_id) REFERENCES emails(id)
                );
                
                CREATE TABLE IF NOT EXISTS resume (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    data TEXT NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);
                CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company);
                CREATE INDEX IF NOT EXISTS idx_interviews_app ON interviews(application_id);
                CREATE INDEX IF NOT EXISTS idx_interviews_scheduled ON interviews(scheduled_at);
                CREATE INDEX IF NOT EXISTS idx_emails_status ON emails(status);
                CREATE INDEX IF NOT EXISTS idx_emails_scheduled ON emails(scheduled_for);
                CREATE INDEX IF NOT EXISTS idx_calendar_start ON calendar_events(start_time);
            """)
    
    def save_job(self, job: JobListing) -> str:
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO jobs 
                (id, title, company, location, url, source, description, 
                 requirements, salary, salary_range, posted_date, benefits, 
                 culture_notes, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                job.id, job.title, job.company, job.location, job.url,
                job.source.value, job.description, json.dumps(job.requirements),
                job.salary, job.salary_range, job.posted_date, job.benefits,
                job.culture_notes, job.scraped_at.isoformat()
            ))
        return job.id
    
    def get_job(self, job_id: str) -> Optional[JobListing]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
        
        if row:
            return self._row_to_job(row)
        return None
    
    def get_jobs(self, company: Optional[str] = None, limit: int = 100) -> List[JobListing]:
        with self._get_conn() as conn:
            if company:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE company LIKE ? ORDER BY scraped_at DESC LIMIT ?",
                    (f"%{company}%", limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs ORDER BY scraped_at DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            
            return [self._row_to_job(row) for row in rows]
    
    def _row_to_job(self, row: sqlite3.Row) -> JobListing:
        return JobListing(
            id=row["id"],
            title=row["title"],
            company=row["company"],
            location=row["location"] or "",
            url=row["url"] or "",
            source=JobSource(row["source"]) if row["source"] else JobSource.OTHER,
            description=row["description"] or "",
            requirements=json.loads(row["requirements"]) if row["requirements"] else [],
            salary=row["salary"],
            salary_range=row["salary_range"],
            posted_date=row["posted_date"],
            benefits=row["benefits"] or "",
            culture_notes=row["culture_notes"] or "",
            scraped_at=datetime.fromisoformat(row["scraped_at"]) if row["scraped_at"] else datetime.now()
        )
    
    def save_application(self, app: Application) -> str:
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO applications
                (id, job_id, status, tailored_resume_path, cover_letter_path,
                 applied_at, notes, follow_up_date, contact_name, contact_email,
                 priority, salary_expected, salary_offered, start_date,
                 reasons_to_accept, reasons_to_reject)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                app.id, app.job.id, app.status.value, app.tailored_resume_path,
                app.cover_letter_path, 
                app.applied_at.isoformat() if app.applied_at else None,
                app.notes, 
                app.follow_up_date.isoformat() if app.follow_up_date else None,
                app.contact_name, app.contact_email, app.priority,
                app.salary_expected, app.salary_offered, app.start_date,
                json.dumps(app.reasons_to_accept), json.dumps(app.reasons_to_reject)
            ))
        return app.id
    
    def get_application(self, app_id: str) -> Optional[Application]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM applications WHERE id = ?", (app_id,)
            ).fetchone()
        
        if row:
            job = self.get_job(row["job_id"]) if row["job_id"] else None
            if job:
                return Application(
                    id=row["id"],
                    job=job,
                    status=ApplicationStatus(row["status"]),
                    tailored_resume_path=row["tailored_resume_path"],
                    cover_letter_path=row["cover_letter_path"],
                    applied_at=datetime.fromisoformat(row["applied_at"]) if row["applied_at"] else None,
                    notes=row["notes"] or "",
                    follow_up_date=datetime.fromisoformat(row["follow_up_date"]) if row["follow_up_date"] else None,
                    contact_name=row["contact_name"],
                    contact_email=row["contact_email"],
                    priority=row["priority"] or 1,
                    salary_expected=row["salary_expected"],
                    salary_offered=row["salary_offered"],
                    start_date=row["start_date"],
                    reasons_to_accept=json.loads(row["reasons_to_accept"]) if row["reasons_to_accept"] else [],
                    reasons_to_reject=json.loads(row["reasons_to_reject"]) if row["reasons_to_reject"] else [],
                )
        return None
    
    def get_applications(self, status: Optional[ApplicationStatus] = None, 
                         limit: int = 100) -> List[Application]:
        with self._get_conn() as conn:
            if status:
                rows = conn.execute(
                    """SELECT * FROM applications WHERE status = ? 
                       ORDER BY created_at DESC LIMIT ?""",
                    (status.value, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM applications ORDER BY created_at DESC LIMIT ?""",
                    (limit,)
                ).fetchall()
            
            apps = []
            for row in rows:
                job = self.get_job(row["job_id"])
                if job:
                    apps.append(Application(
                        id=row["id"],
                        job=job,
                        status=ApplicationStatus(row["status"]),
                        tailored_resume_path=row["tailored_resume_path"],
                        cover_letter_path=row["cover_letter_path"],
                        applied_at=datetime.fromisoformat(row["applied_at"]) if row["applied_at"] else None,
                        notes=row["notes"] or "",
                        follow_up_date=datetime.fromisoformat(row["follow_up_date"]) if row["follow_up_date"] else None,
                        contact_name=row["contact_name"],
                        contact_email=row["contact_email"],
                        priority=row["priority"] or 1,
                    ))
            return apps
    
    def save_contact(self, contact: Contact) -> str:
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO contacts
                (id, name, email, title, company, linkedin_url, phone, 
                 notes, source, met_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                contact.id, contact.name, contact.email, contact.title,
                contact.company, contact.linkedin_url, contact.phone,
                contact.notes, contact.source, contact.met_at,
                contact.created_at.isoformat()
            ))
        return contact.id
    
    def get_contact(self, contact_id: str) -> Optional[Contact]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM contacts WHERE id = ?", (contact_id,)
            ).fetchone()
        
        if row:
            return self._row_to_contact(row)
        return None
    
    def get_contacts(self, company: Optional[str] = None, limit: int = 100) -> List[Contact]:
        with self._get_conn() as conn:
            if company:
                rows = conn.execute(
                    """SELECT * FROM contacts WHERE company LIKE ? OR name LIKE ?
                       ORDER BY created_at DESC LIMIT ?""",
                    (f"%{company}%", f"%{company}%", limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM contacts ORDER BY created_at DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            
            return [self._row_to_contact(row) for row in rows]
    
    def _row_to_contact(self, row: sqlite3.Row) -> Contact:
        return Contact(
            id=row["id"],
            name=row["name"],
            email=row["email"] or "",
            title=row["title"] or "",
            company=row["company"] or "",
            linkedin_url=row["linkedin_url"] or "",
            phone=row["phone"] or "",
            notes=row["notes"] or "",
            source=row["source"] or "",
            met_at=row["met_at"],
            created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else datetime.now()
        )
    
    def save_interview(self, interview: Interview) -> str:
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO interviews
                (id, application_id, interview_type, scheduled_at, duration_minutes,
                 status, interviewer_names, interviewer_titles, location,
                 meeting_link, notes, questions_asked, answers_provided,
                 feedback, rating, follow_up_items, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                interview.id, interview.application_id, interview.interview_type.value,
                interview.scheduled_at.isoformat(), interview.duration_minutes,
                interview.status.value, json.dumps(interview.interviewer_names),
                json.dumps(interview.interviewer_titles), interview.location,
                interview.meeting_link, interview.notes, json.dumps(interview.questions_asked),
                json.dumps(interview.answers_provided), interview.feedback,
                interview.rating, json.dumps(interview.follow_up_items),
                interview.created_at.isoformat(), datetime.now().isoformat()
            ))
        return interview.id
    
    def get_interview(self, interview_id: str) -> Optional[Interview]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM interviews WHERE id = ?", (interview_id,)
            ).fetchone()
        
        if row:
            return self._row_to_interview(row)
        return None
    
    def get_interviews(self, application_id: Optional[str] = None,
                       upcoming: bool = False, limit: int = 100) -> List[Interview]:
        with self._get_conn() as conn:
            query = "SELECT * FROM interviews WHERE 1=1"
            params = []
            
            if application_id:
                query += " AND application_id = ?"
                params.append(application_id)
            
            if upcoming:
                query += " AND scheduled_at > ? AND status = ?"
                params.extend([datetime.now().isoformat(), InterviewStatus.SCHEDULED.value])
            
            query += " ORDER BY scheduled_at DESC LIMIT ?"
            params.append(limit)
            
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_interview(row) for row in rows]
    
    def get_upcoming_interviews(self, days: int = 7) -> List[Interview]:
        with self._get_conn() as conn:
            end_date = (datetime.now() + timedelta(days=days)).isoformat()
            rows = conn.execute("""
                SELECT * FROM interviews 
                WHERE scheduled_at BETWEEN ? AND ?
                AND status = ?
                ORDER BY scheduled_at ASC
            """, (datetime.now().isoformat(), end_date, InterviewStatus.SCHEDULED.value)).fetchall()
            return [self._row_to_interview(row) for row in rows]
    
    def _row_to_interview(self, row: sqlite3.Row) -> Interview:
        return Interview(
            id=row["id"],
            application_id=row["application_id"] or "",
            interview_type=InterviewType(row["interview_type"]),
            scheduled_at=datetime.fromisoformat(row["scheduled_at"]),
            duration_minutes=row["duration_minutes"] or 60,
            status=InterviewStatus(row["status"]),
            interviewer_names=json.loads(row["interviewer_names"]) if row["interviewer_names"] else [],
            interviewer_titles=json.loads(row["interviewer_titles"]) if row["interviewer_titles"] else [],
            location=row["location"] or "",
            meeting_link=row["meeting_link"] or "",
            notes=row["notes"] or "",
            questions_asked=json.loads(row["questions_asked"]) if row["questions_asked"] else [],
            answers_provided=json.loads(row["answers_provided"]) if row["answers_provided"] else [],
            feedback=row["feedback"] or "",
            rating=row["rating"] or 0,
            follow_up_items=json.loads(row["follow_up_items"]) if row["follow_up_items"] else [],
        )
    
    def save_email(self, email: Email) -> str:
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO emails
                (id, recipient_email, recipient_name, email_type, subject, body,
                 status, application_id, contact_id, job_id, sent_at,
                 replied_at, scheduled_for, thread_id, attachments, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                email.id, email.recipient_email, email.recipient_name,
                email.email_type.value, email.subject, email.body,
                email.status.value, email.application_id, email.contact_id,
                email.job_id, email.sent_at.isoformat() if email.sent_at else None,
                email.replied_at.isoformat() if email.replied_at else None,
                email.scheduled_for.isoformat() if email.scheduled_for else None,
                email.thread_id, json.dumps(email.attachments),
                email.created_at.isoformat()
            ))
        return email.id
    
    def get_email(self, email_id: str) -> Optional[Email]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM emails WHERE id = ?", (email_id,)
            ).fetchone()
        
        if row:
            return self._row_to_email(row)
        return None
    
    def get_emails(self, status: Optional[EmailStatus] = None,
                   email_type: Optional[EmailType] = None,
                   pending: bool = False, limit: int = 100) -> List[Email]:
        with self._get_conn() as conn:
            query = "SELECT * FROM emails WHERE 1=1"
            params = []
            
            if status:
                query += " AND status = ?"
                params.append(status.value)
            
            if email_type:
                query += " AND email_type = ?"
                params.append(email_type.value)
            
            if pending:
                query += " AND status = ? AND scheduled_for <= ?"
                params.extend([EmailStatus.DRAFT.value, datetime.now().isoformat()])
            
            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_email(row) for row in rows]
    
    def get_pending_emails(self) -> List[Email]:
        return self.get_emails(pending=True)
    
    def get_emails_for_application(self, app_id: str) -> List[Email]:
        with self._get_conn() as conn:
            rows = conn.execute("""
                SELECT * FROM emails 
                WHERE application_id = ? OR job_id = ?
                ORDER BY created_at DESC
            """, (app_id, app_id)).fetchall()
            return [self._row_to_email(row) for row in rows]
    
    def _row_to_email(self, row: sqlite3.Row) -> Email:
        return Email(
            id=row["id"],
            recipient_email=row["recipient_email"],
            recipient_name=row["recipient_name"] or "",
            email_type=EmailType(row["email_type"]),
            subject=row["subject"],
            body=row["body"],
            status=EmailStatus(row["status"]),
            application_id=row["application_id"],
            contact_id=row["contact_id"],
            job_id=row["job_id"],
            sent_at=datetime.fromisoformat(row["sent_at"]) if row["sent_at"] else None,
            replied_at=datetime.fromisoformat(row["replied_at"]) if row["replied_at"] else None,
            scheduled_for=datetime.fromisoformat(row["scheduled_for"]) if row["scheduled_for"] else None,
            thread_id=row["thread_id"] or "",
            attachments=json.loads(row["attachments"]) if row["attachments"] else [],
        )
    
    def save_calendar_event(self, event: CalendarEvent) -> str:
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO calendar_events
                (id, title, description, event_type, start_time, end_time,
                 location, meeting_link, reminder_minutes, application_id,
                 interview_id, email_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                event.id, event.title, event.description, event.event_type,
                event.start_time.isoformat(), 
                event.end_time.isoformat() if event.end_time else None,
                event.location, event.meeting_link, event.reminder_minutes,
                event.application_id, event.interview_id, event.email_id,
                event.created_at.isoformat()
            ))
        return event.id
    
    def get_calendar_events(self, start_date: Optional[datetime] = None,
                            end_date: Optional[datetime] = None,
                            limit: int = 100) -> List[CalendarEvent]:
        with self._get_conn() as conn:
            query = "SELECT * FROM calendar_events WHERE 1=1"
            params = []
            
            if start_date:
                query += " AND start_time >= ?"
                params.append(start_date.isoformat())
            
            if end_date:
                query += " AND start_time <= ?"
                params.append(end_date.isoformat())
            
            query += " ORDER BY start_time ASC LIMIT ?"
            params.append(limit)
            
            rows = conn.execute(query, params).fetchall()
            return [CalendarEvent(
                id=row["id"],
                title=row["title"],
                description=row["description"] or "",
                event_type=row["event_type"] or "other",
                start_time=datetime.fromisoformat(row["start_time"]),
                end_time=datetime.fromisoformat(row["end_time"]) if row["end_time"] else None,
                location=row["location"] or "",
                meeting_link=row["meeting_link"] or "",
                reminder_minutes=row["reminder_minutes"] or 15,
                application_id=row["application_id"],
                interview_id=row["interview_id"],
                email_id=row["email_id"],
            ) for row in rows]
    
    def get_upcoming_events(self, days: int = 7) -> List[CalendarEvent]:
        return self.get_calendar_events(
            start_date=datetime.now(),
            end_date=datetime.now() + timedelta(days=days)
        )
    
    def save_resume(self, resume: Resume):
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO resume (id, data, updated_at)
                VALUES (1, ?, ?)
            """, (json.dumps(resume.to_dict()), datetime.now().isoformat()))
    
    def get_resume(self) -> Optional[Resume]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT data FROM resume WHERE id = 1"
            ).fetchone()
        
        if row:
            return Resume.from_dict(json.loads(row["data"]))
        return None
    
    def delete_application(self, app_id: str):
        with self._get_conn() as conn:
            conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
    
    def delete_interview(self, interview_id: str):
        with self._get_conn() as conn:
            conn.execute("DELETE FROM interviews WHERE id = ?", (interview_id,))
    
    def delete_email(self, email_id: str):
        with self._get_conn() as conn:
            conn.execute("DELETE FROM emails WHERE id = ?", (email_id,))
    
    def get_stats(self) -> dict:
        with self._get_conn() as conn:
            total_apps = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
            
            by_status = {}
            for status in ApplicationStatus:
                count = conn.execute(
                    "SELECT COUNT(*) FROM applications WHERE status = ?",
                    (status.value,)
                ).fetchone()[0]
                by_status[status.value] = count
            
            total_interviews = conn.execute("SELECT COUNT(*) FROM interviews").fetchone()[0]
            upcoming_interviews = conn.execute(
                """SELECT COUNT(*) FROM interviews 
                   WHERE scheduled_at > ? AND status = ?""",
                (datetime.now().isoformat(), InterviewStatus.SCHEDULED.value)
            ).fetchone()[0]
            
            total_emails_sent = conn.execute(
                "SELECT COUNT(*) FROM emails WHERE status = ?",
                (EmailStatus.SENT.value,)
            ).fetchone()[0]
            
            total_contacts = conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
            
            return {
                "total_applications": total_apps,
                "applications_by_status": by_status,
                "total_interviews": total_interviews,
                "upcoming_interviews": upcoming_interviews,
                "total_emails_sent": total_emails_sent,
                "total_contacts": total_contacts,
            }
