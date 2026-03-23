#!/usr/bin/env python3
"""
PostgreSQL Database module for job hunt application tracking.
"""

import os
import json
import uuid
from datetime import datetime, timedelta
from typing import Optional, List
from contextlib import contextmanager

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False

from .models import (
    JobListing, Resume, Application, ApplicationStatus, JobSource,
    Contact, Interview, InterviewType, InterviewStatus,
    Email, EmailType, EmailStatus, CalendarEvent
)


def get_db_url() -> str:
    """Get database URL from environment or config."""
    return os.environ.get('DATABASE_URL', 'postgresql://localhost/jobhunt')


class JobHuntDB:
    def __init__(self, db_url: str = None):
        self.db_url = db_url or get_db_url()
        
        if not PSYCOPG2_AVAILABLE:
            raise ImportError("psycopg2 required. Run: pip install psycopg2-binary")
        
        self._init_db()
    
    @contextmanager
    def _get_conn(self):
        conn = psycopg2.connect(self.db_url)
        conn.autocommit = True
        try:
            yield conn
        finally:
            conn.close()
    
    def _init_db(self):
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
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
                        scraped_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS resumes (
                        id TEXT PRIMARY KEY,
                        name TEXT,
                        email TEXT,
                        phone TEXT,
                        location TEXT,
                        summary TEXT,
                        linkedin_url TEXT,
                        github_url TEXT,
                        experience JSONB,
                        education JSONB,
                        skills JSONB,
                        projects JSONB,
                        certifications JSONB,
                        languages JSONB,
                        created_at TIMESTAMP DEFAULT NOW(),
                        updated_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS applications (
                        id TEXT PRIMARY KEY,
                        job_id TEXT REFERENCES jobs(id),
                        status TEXT DEFAULT 'saved',
                        applied_at TIMESTAMP,
                        contact_name TEXT,
                        contact_email TEXT,
                        notes TEXT,
                        resume_id TEXT,
                        created_at TIMESTAMP DEFAULT NOW(),
                        updated_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                
                cur.execute("""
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
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS interviews (
                        id TEXT PRIMARY KEY,
                        application_id TEXT REFERENCES applications(id),
                        interview_type TEXT,
                        status TEXT DEFAULT 'scheduled',
                        scheduled_at TIMESTAMP,
                        duration_minutes INTEGER,
                        interviewer_names JSONB,
                        meeting_link TEXT,
                        questions_asked JSONB,
                        answers_provided JSONB,
                        feedback TEXT,
                        rating INTEGER,
                        follow_up_items JSONB,
                        created_at TIMESTAMP DEFAULT NOW(),
                        updated_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS emails (
                        id TEXT PRIMARY KEY,
                        application_id TEXT REFERENCES applications(id),
                        contact_id TEXT REFERENCES contacts(id),
                        subject TEXT,
                        body TEXT,
                        email_type TEXT,
                        status TEXT DEFAULT 'draft',
                        sent_at TIMESTAMP,
                        recipient_email TEXT,
                        recipient_name TEXT,
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS calendar_events (
                        id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        description TEXT,
                        event_type TEXT,
                        start_time TIMESTAMP,
                        end_time TIMESTAMP,
                        meeting_link TEXT,
                        application_id TEXT REFERENCES applications(id),
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                
                conn.commit()
    
    def save_job(self, job: JobListing):
        with self._get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO jobs (id, title, company, location, url, source, description)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        title = EXCLUDED.title,
                        company = EXCLUDED.company,
                        location = EXCLUDED.location,
                        url = EXCLUDED.url,
                        source = EXCLUDED.source,
                        description = EXCLUDED.description
                """, (job.id, job.title, job.company, job.location, job.url, 
                      job.source.value if job.source else None, job.description))
    
    def get_job(self, job_id: str) -> Optional[JobListing]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM jobs WHERE id = %s", (job_id,))
                row = cur.fetchone()
                if row:
                    return self._row_to_job(row)
                return None
    
    def get_jobs(self, limit: int = 100, source: str = None) -> List[JobListing]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if source:
                    cur.execute("SELECT * FROM jobs ORDER BY scraped_at DESC LIMIT %s", (limit,))
                else:
                    cur.execute("SELECT * FROM jobs ORDER BY scraped_at DESC LIMIT %s", (limit,))
                return [self._row_to_job(row) for row in cur.fetchall()]
    
    def _row_to_job(self, row) -> JobListing:
        return JobListing(
            id=row['id'],
            title=row['title'],
            company=row['company'],
            location=row.get('location', ''),
            url=row.get('url', ''),
            source=JobSource(row['source']) if row.get('source') else JobSource.DIRECT,
            description=row.get('description', '')
        )
    
    def save_resume(self, resume: Resume):
        with self._get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO resumes (id, name, email, phone, location, summary, 
                                       linkedin_url, github_url, experience, education, 
                                       skills, projects, certifications, languages)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        email = EXCLUDED.email,
                        phone = EXCLUDED.phone,
                        location = EXCLUDED.location,
                        summary = EXCLUDED.summary,
                        linkedin_url = EXCLUDED.linkedin_url,
                        github_url = EXCLUDED.github_url,
                        experience = EXCLUDED.experience,
                        education = EXCLUDED.education,
                        skills = EXCLUDED.skills,
                        projects = EXCLUDED.projects,
                        certifications = EXCLUDED.certifications,
                        languages = EXCLUDED.languages,
                        updated_at = NOW()
                """, (resume.id, resume.name, resume.email, resume.phone, resume.location,
                      resume.summary, resume.linkedin_url, resume.github_url,
                      json.dumps(resume.experience), json.dumps(resume.education),
                      json.dumps(resume.skills), json.dumps(resume.projects),
                      json.dumps(resume.certifications), json.dumps(resume.languages)))
    
    def get_resume(self) -> Optional[Resume]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM resumes ORDER BY updated_at DESC LIMIT 1")
                row = cur.fetchone()
                if row:
                    return self._row_to_resume(row)
                return None
    
    def _row_to_resume(self, row) -> Resume:
        return Resume(
            id=row['id'],
            name=row['name'] or '',
            email=row['email'] or '',
            phone=row['phone'] or '',
            location=row['location'] or '',
            summary=row['summary'] or '',
            linkedin_url=row['linkedin_url'] or '',
            github_url=row['github_url'] or '',
            experience=json.loads(row['experience']) if row.get('experience') else [],
            education=json.loads(row['education']) if row.get('education') else [],
            skills=json.loads(row['skills']) if row.get('skills') else [],
            projects=json.loads(row['projects']) if row.get('projects') else [],
            certifications=json.loads(row['certifications']) if row.get('certifications') else [],
            languages=json.loads(row['languages']) if row.get('languages') else []
        )
    
    def save_application(self, app: Application):
        with self._get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO applications (id, job_id, status, applied_at, 
                                            contact_name, contact_email, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        status = EXCLUDED.status,
                        applied_at = EXCLUDED.applied_at,
                        notes = EXCLUDED.notes,
                        updated_at = NOW()
                """, (app.id, app.job.id if app.job else None, app.status.value,
                      app.applied_at, app.contact_name, app.contact_email, app.notes))
    
    def get_application(self, app_id: str) -> Optional[Application]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM applications WHERE id = %s", (app_id,))
                row = cur.fetchone()
                if row:
                    job = self.get_job(row['job_id']) if row['job_id'] else None
                    return Application(
                        id=row['id'],
                        job=job,
                        status=ApplicationStatus(row['status']),
                        applied_at=row['applied_at'],
                        contact_name=row.get('contact_name'),
                        contact_email=row.get('contact_email'),
                        notes=row.get('notes', '')
                    )
                return None
    
    def get_applications(self, limit: int = 100, status: str = None) -> List[Application]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if status:
                    cur.execute("SELECT * FROM applications WHERE status = %s ORDER BY updated_at DESC LIMIT %s", (status, limit))
                else:
                    cur.execute("SELECT * FROM applications ORDER BY updated_at DESC LIMIT %s", (limit,))
                apps = []
                for row in cur.fetchall():
                    job = self.get_job(row['job_id']) if row['job_id'] else None
                    apps.append(Application(
                        id=row['id'],
                        job=job,
                        status=ApplicationStatus(row['status']),
                        applied_at=row['applied_at'],
                        contact_name=row.get('contact_name'),
                        contact_email=row.get('contact_email'),
                        notes=row.get('notes', '')
                    ))
                return apps
    
    def save_contact(self, contact: Contact):
        with self._get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO contacts (id, name, email, title, company, linkedin_url, phone, notes, source)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        email = EXCLUDED.email,
                        title = EXCLUDED.title,
                        company = EXCLUDED.company,
                        linkedin_url = EXCLUDED.linkedin_url,
                        notes = EXCLUDED.notes
                """, (contact.id, contact.name, contact.email, contact.title, contact.company,
                      contact.linkedin_url, contact.phone, contact.notes, contact.source))
    
    def get_contacts(self) -> List[Contact]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM contacts ORDER BY created_at DESC")
                return [Contact(
                    id=row['id'],
                    name=row['name'],
                    email=row.get('email', ''),
                    title=row.get('title', ''),
                    company=row.get('company', ''),
                    linkedin_url=row.get('linkedin_url', ''),
                    phone=row.get('phone', ''),
                    notes=row.get('notes', ''),
                    source=row.get('source', '')
                ) for row in cur.fetchall()]
    
    def save_interview(self, interview: Interview):
        with self._get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO interviews (id, application_id, interview_type, status, 
                                          scheduled_at, duration_minutes, interviewer_names,
                                          meeting_link, questions_asked, answers_provided,
                                          feedback, rating, follow_up_items)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        status = EXCLUDED.status,
                        scheduled_at = EXCLUDED.scheduled_at,
                        feedback = EXCLUDED.feedback,
                        rating = EXCLUDED.rating,
                        updated_at = NOW()
                """, (interview.id, interview.application_id, interview.interview_type.value,
                      interview.status.value, interview.scheduled_at, interview.duration_minutes,
                      json.dumps(interview.interviewer_names), interview.meeting_link,
                      json.dumps(interview.questions_asked), json.dumps(interview.answers_provided),
                      interview.feedback, interview.rating, json.dumps(interview.follow_up_items)))
    
    def get_interviews(self, application_id: str = None) -> List[Interview]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if application_id:
                    cur.execute("SELECT * FROM interviews WHERE application_id = %s", (application_id,))
                else:
                    cur.execute("SELECT * FROM interviews ORDER BY scheduled_at DESC")
                return [Interview(
                    id=row['id'],
                    application_id=row['application_id'],
                    interview_type=InterviewType(row['interview_type']),
                    status=InterviewStatus(row['status']),
                    scheduled_at=row['scheduled_at'],
                    duration_minutes=row.get('duration_minutes'),
                    interviewer_names=json.loads(row['interviewer_names']) if row.get('interviewer_names') else [],
                    meeting_link=row.get('meeting_link', ''),
                    questions_asked=json.loads(row['questions_asked']) if row.get('questions_asked') else [],
                    answers_provided=json.loads(row['answers_provided']) if row.get('answers_provided') else [],
                    feedback=row.get('feedback', ''),
                    rating=row.get('rating', 0),
                    follow_up_items=json.loads(row['follow_up_items']) if row.get('follow_up_items') else []
                ) for row in cur.fetchall()]
    
    def get_interview(self, interview_id: str) -> Optional[Interview]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM interviews WHERE id = %s", (interview_id,))
                row = cur.fetchone()
                if row:
                    return Interview(
                        id=row['id'],
                        application_id=row['application_id'],
                        interview_type=InterviewType(row['interview_type']),
                        status=InterviewStatus(row['status']),
                        scheduled_at=row['scheduled_at'],
                        duration_minutes=row.get('duration_minutes'),
                        interviewer_names=json.loads(row['interviewer_names']) if row.get('interviewer_names') else [],
                        meeting_link=row.get('meeting_link', ''),
                        questions_asked=json.loads(row['questions_asked']) if row.get('questions_asked') else [],
                        answers_provided=json.loads(row['answers_provided']) if row.get('answers_provided') else [],
                        feedback=row.get('feedback', ''),
                        rating=row.get('rating', 0),
                        follow_up_items=json.loads(row['follow_up_items']) if row.get('follow_up_items') else []
                    )
                return None
    
    def get_pending_emails(self) -> List[Email]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM emails 
                    WHERE status = 'draft' AND sent_at IS NULL
                    ORDER BY created_at DESC
                """)
                return [Email(
                    id=row['id'],
                    application_id=row['application_id'],
                    contact_id=row['contact_id'],
                    subject=row['subject'],
                    body=row['body'],
                    email_type=EmailType(row['email_type']),
                    status=EmailStatus(row['status']),
                    sent_at=row['sent_at'],
                    recipient_email=row.get('recipient_email', ''),
                    recipient_name=row.get('recipient_name', '')
                ) for row in cur.fetchall()]
    
    def get_contact(self, contact_id: str) -> Optional[Contact]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM contacts WHERE id = %s", (contact_id,))
                row = cur.fetchone()
                if row:
                    return Contact(
                        id=row['id'],
                        name=row['name'],
                        email=row.get('email', ''),
                        title=row.get('title', ''),
                        company=row.get('company', ''),
                        linkedin_url=row.get('linkedin_url', ''),
                        phone=row.get('phone', ''),
                        notes=row.get('notes', ''),
                        source=row.get('source', '')
                    )
                return None
    
    def get_email(self, email_id: str) -> Optional[Email]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM emails WHERE id = %s", (email_id,))
                row = cur.fetchone()
                if row:
                    return Email(
                        id=row['id'],
                        application_id=row['application_id'],
                        contact_id=row['contact_id'],
                        subject=row['subject'],
                        body=row['body'],
                        email_type=EmailType(row['email_type']),
                        status=EmailStatus(row['status']),
                        sent_at=row['sent_at'],
                        recipient_email=row.get('recipient_email', ''),
                        recipient_name=row.get('recipient_name', '')
                    )
                return None
    
    def get_upcoming_interviews(self, days: int = 7) -> List[Interview]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM interviews 
                    WHERE scheduled_at BETWEEN NOW() AND NOW() + INTERVAL '%s days'
                    AND status = 'scheduled'
                    ORDER BY scheduled_at ASC
                """, (days,))
                return [Interview(
                    id=row['id'],
                    application_id=row['application_id'],
                    interview_type=InterviewType(row['interview_type']),
                    status=InterviewStatus(row['status']),
                    scheduled_at=row['scheduled_at'],
                    duration_minutes=row.get('duration_minutes'),
                    interviewer_names=json.loads(row['interviewer_names']) if row.get('interviewer_names') else [],
                    meeting_link=row.get('meeting_link', ''),
                    questions_asked=[],
                    answers_provided=[],
                    feedback='',
                    rating=0,
                    follow_up_items=[]
                ) for row in cur.fetchall()]
    
    def save_email(self, email: Email):
        with self._get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO emails (id, application_id, contact_id, subject, body, 
                                       email_type, status, sent_at, recipient_email, recipient_name)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        subject = EXCLUDED.subject,
                        body = EXCLUDED.body,
                        status = EXCLUDED.status,
                        sent_at = EXCLUDED.sent_at
                """, (email.id, email.application_id, email.contact_id, email.subject, email.body,
                      email.email_type.value, email.status.value, email.sent_at,
                      email.recipient_email, email.recipient_name))
    
    def get_emails(self, limit: int = 100) -> List[Email]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM emails ORDER BY created_at DESC LIMIT %s", (limit,))
                return [Email(
                    id=row['id'],
                    application_id=row['application_id'],
                    contact_id=row['contact_id'],
                    subject=row['subject'],
                    body=row['body'],
                    email_type=EmailType(row['email_type']),
                    status=EmailStatus(row['status']),
                    sent_at=row['sent_at'],
                    recipient_email=row.get('recipient_email', ''),
                    recipient_name=row.get('recipient_name', '')
                ) for row in cur.fetchall()]
    
    def get_emails_for_application(self, app_id: str) -> List[Email]:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM emails WHERE application_id = %s ORDER BY created_at DESC", (app_id,))
                return [Email(
                    id=row['id'],
                    application_id=row['application_id'],
                    contact_id=row['contact_id'],
                    subject=row['subject'],
                    body=row['body'],
                    email_type=EmailType(row['email_type']),
                    status=EmailStatus(row['status']),
                    sent_at=row['sent_at'],
                    recipient_email=row.get('recipient_email', ''),
                    recipient_name=row.get('recipient_name', '')
                ) for row in cur.fetchall()]
    
    def get_stats(self) -> dict:
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                stats = {}
                
                cur.execute("SELECT COUNT(*) as total FROM applications")
                stats['total_applications'] = cur.fetchone()['total']
                
                cur.execute("SELECT COUNT(*) as total FROM interviews WHERE status = 'scheduled' AND scheduled_at > NOW()")
                stats['upcoming_interviews'] = cur.fetchone()['total']
                
                cur.execute("SELECT COUNT(*) as total FROM emails WHERE status = 'sent'")
                stats['total_emails_sent'] = cur.fetchone()['total']
                
                cur.execute("SELECT COUNT(*) as total FROM contacts")
                stats['total_contacts'] = cur.fetchone()['total']
                
                cur.execute("SELECT status, COUNT(*) as count FROM applications GROUP BY status")
                stats['applications_by_status'] = {row['status']: row['count'] for row in cur.fetchall()}
                
                return stats
    
    def get_upcoming_events(self, days: int = 30):
        with self._get_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM calendar_events 
                    WHERE start_time BETWEEN NOW() AND NOW() + INTERVAL '%s days'
                    ORDER BY start_time ASC
                """, (days,))
                return [CalendarEvent(
                    id=row['id'],
                    title=row['title'],
                    description=row.get('description', ''),
                    event_type=row.get('event_type', ''),
                    start_time=row['start_time'],
                    end_time=row.get('end_time'),
                    meeting_link=row.get('meeting_link', '')
                ) for row in cur.fetchall()]
