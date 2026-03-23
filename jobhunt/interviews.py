#!/usr/bin/env python3
"""
Interview tracker module - Schedule, prepare for, and track interviews.
"""

import json
import uuid
from datetime import datetime, timedelta
from typing import Optional, List

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

from .models import (
    Interview, InterviewType, InterviewStatus,
    Application, JobListing, Resume, CalendarEvent
)


class InterviewPrep:
    def __init__(self, model: str = "llama3"):
        self.model = model
    
    def generate_questions(
        self,
        job: JobListing,
        resume: Resume,
        interview_type: InterviewType = InterviewType.BEHAVIORAL
    ) -> List[str]:
        """Generate likely interview questions based on job and resume."""
        
        prompt = f"""Based on the following job posting and candidate, generate 10 likely interview questions.

JOB:
Title: {job.title}
Company: {job.company}
Description: {job.description[:1000]}
Requirements: {', '.join(job.requirements[:5])}

CANDIDATE:
Skills: {', '.join(resume.skills[:15])}
Experience: {len(resume.experience)} positions
Summary: {resume.summary}

INTERVIEW TYPE: {interview_type.value.replace('_', ' ').title()}

Generate questions that:
- Are relevant to the job requirements
- Challenge the candidate's experience
- Include both technical and behavioral questions
- Match the interview type ({interview_type.value.replace('_', ' ')})

Return as a JSON array of question strings.
"""
        
        if OLLAMA_AVAILABLE:
            try:
                response = ollama.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.7, "format": "json"}
                )
                
                content = response["message"]["content"].strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                return json.loads(content.strip())
                
            except Exception as e:
                print(f"LLM generation failed: {e}")
        
        return self._get_default_questions(interview_type)
    
    def generate_answers(
        self,
        job: JobListing,
        resume: Resume,
        question: str
    ) -> str:
        """Generate a strong answer to an interview question."""
        
        prompt = f"""Give a strong, compelling answer to this interview question.

QUESTION: {question}

JOB:
Title: {job.title}
Company: {job.company}
Description: {job.description[:500]}

CANDIDATE:
{self._format_resume_for_prompt(resume)}

Write a 2-3 sentence answer that:
- Demonstrates relevant experience/skills
- Uses specific examples when possible
- Shows enthusiasm for the role
- Is confident but not arrogant
"""
        
        if OLLAMA_AVAILABLE:
            try:
                response = ollama.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.7}
                )
                return response["message"]["content"].strip()
            except:
                pass
        
        return "I would approach this by... [Generate with LLM for better answers]"
    
    def generate_questions_to_ask(
        self,
        job: JobListing,
        interview_type: InterviewType = InterviewType.BEHAVIORAL
    ) -> List[str]:
        """Generate intelligent questions to ask the interviewer."""
        
        prompt = f"""Generate 8 thoughtful questions to ask during a job interview.

JOB:
Title: {job.title}
Company: {job.company}
Description: {job.description[:500]}

INTERVIEW TYPE: {interview_type.value.replace('_', ' ').title()}

Generate questions that:
- Show genuine interest in the role/company
- Reveal company culture and expectations
- Are appropriate for {interview_type.value.replace('_', ' ')} interviews
- Demonstrate you've done your research

Include questions about:
- Day-to-day responsibilities
- Team dynamics
- Growth opportunities
- Challenges facing the team
- Success metrics for the role

Return as a JSON array of question strings.
"""
        
        if OLLAMA_AVAILABLE:
            try:
                response = ollama.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.7, "format": "json"}
                )
                
                content = response["message"]["content"].strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                return json.loads(content.strip())
                
            except Exception as e:
                print(f"LLM generation failed: {e}")
        
        return self._get_default_questions_to_ask()
    
    def generate_prep_summary(
        self,
        job: JobListing,
        resume: Resume,
        interview: Interview
    ) -> str:
        """Generate an interview preparation summary."""
        
        prompt = f"""Create an interview preparation summary.

JOB:
Title: {job.title}
Company: {job.company}
Location: {job.location}
Requirements: {', '.join(job.requirements[:5])}

CANDIDATE:
Name: {resume.name}
Skills: {', '.join(resume.skills[:10])}
Experience: {len(resume.experience)} positions

INTERVIEW:
Type: {interview.interview_type.value.replace('_', ' ')}
Scheduled: {interview.scheduled_at.strftime('%A, %B %d at %I:%M %p')}
Duration: {interview.duration_minutes} minutes
Interviewers: {', '.join(interview.interviewer_names) if interview.interviewer_names else 'TBD'}

Create a concise prep summary covering:
1. Key talking points (why you're a good fit)
2. Topics to research
3. What to wear
4. Logistical reminders
5. 3 strength areas to highlight
6. 2 potential weaknesses to address

Keep it practical and actionable.
"""
        
        if OLLAMA_AVAILABLE:
            try:
                response = ollama.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.7}
                )
                return response["message"]["content"].strip()
            except:
                pass
        
        return "Run with LLM for detailed prep summary."
    
    def _format_resume_for_prompt(self, resume: Resume) -> str:
        """Format resume for LLM prompt."""
        parts = [
            f"Skills: {', '.join(resume.skills[:15])}",
            f"Experience:",
        ]
        for exp in resume.experience[:3]:
            parts.append(f"  - {exp.get('title')} at {exp.get('company')}")
            for bullet in exp.get("bullets", [])[:2]:
                parts.append(f"    * {bullet}")
        return "\n".join(parts)
    
    def _get_default_questions(self, interview_type: InterviewType) -> List[str]:
        """Get default questions by interview type."""
        common = [
            "Tell me about yourself.",
            "Why are you interested in this position?",
            "What are your greatest strengths?",
            "What is your biggest weakness?",
            "Where do you see yourself in 5 years?",
        ]
        
        behavioral = [
            "Describe a challenging situation and how you handled it.",
            "Tell me about a time you led a team.",
            "Describe a project you're most proud of.",
        ]
        
        technical = [
            "Walk me through a technical problem you solved.",
            "Explain a complex concept to someone without technical background.",
            "What technologies are you most proficient in?",
        ]
        
        if interview_type == InterviewType.TECHNICAL:
            return technical + common
        elif interview_type == InterviewType.BEHAVIORAL:
            return behavioral + common
        else:
            return common
    
    def _get_default_questions_to_ask(self) -> List[str]:
        """Get default questions to ask interviewer."""
        return [
            "What does a typical day look like in this role?",
            "What's the biggest challenge facing the team right now?",
            "How would you describe the team culture?",
            "What does success look like in this position?",
            "How has this role evolved?",
            "What opportunities are there for professional development?",
            "What's your favorite part about working here?",
            "What would you like me to know about this team?",
        ]


class InterviewScheduler:
    def __init__(self):
        self.reminder_minutes = [60, 15, 5]
    
    def schedule_interview(
        self,
        application: Application,
        interview_type: InterviewType,
        scheduled_at: datetime,
        duration_minutes: int = 60,
        interviewer_names: List[str] = None,
        interviewer_titles: List[str] = None,
        location: str = "",
        meeting_link: str = "",
    ) -> Interview:
        """Create a new interview record."""
        
        interview = Interview(
            id=str(uuid.uuid4()),
            application_id=application.id,
            interview_type=interview_type,
            scheduled_at=scheduled_at,
            duration_minutes=duration_minutes,
            interviewer_names=interviewer_names or [],
            interviewer_titles=interviewer_titles or [],
            location=location,
            meeting_link=meeting_link,
        )
        
        return interview
    
    def create_reminders(
        self,
        interview: Interview,
        reminder_minutes: List[int] = None
    ) -> List[CalendarEvent]:
        """Create calendar reminder events for an interview."""
        
        if reminder_minutes is None:
            reminder_minutes = self.reminder_minutes
        
        events = []
        
        for minutes in reminder_minutes:
            reminder_time = interview.scheduled_at - timedelta(minutes=minutes)
            
            event = CalendarEvent(
                id=str(uuid.uuid4()),
                title=f"Interview Reminder: {interview.interview_type.value.replace('_', ' ').title()}",
                description=f"Interview in {minutes} minutes",
                event_type="reminder",
                start_time=reminder_time,
                duration_minutes=5,
                interview_id=interview.id,
                application_id=interview.application_id,
            )
            events.append(event)
        
        main_event = CalendarEvent(
            id=str(uuid.uuid4()),
            title=f"Interview: {interview.interview_type.value.replace('_', ' ').title()}",
            description=f"With {', '.join(interview.interviewer_names) if interview.interviewer_names else 'the team'}",
            event_type="interview",
            start_time=interview.scheduled_at,
            end_time=interview.scheduled_at + timedelta(minutes=interview.duration_minutes),
            location=interview.location,
            meeting_link=interview.meeting_link,
            reminder_minutes=15,
            interview_id=interview.id,
            application_id=interview.application_id,
        )
        events.append(main_event)
        
        return events
    
    def add_notes_after(
        self,
        interview: Interview,
        questions_asked: List[str] = None,
        answers_provided: List[str] = None,
        feedback: str = "",
        rating: int = 0,
        follow_up_items: List[str] = None
    ) -> Interview:
        """Add post-interview notes."""
        
        interview.questions_asked = questions_asked or []
        interview.answers_provided = answers_provided or []
        interview.feedback = feedback
        interview.rating = rating
        interview.follow_up_items = follow_up_items or []
        interview.status = InterviewStatus.COMPLETED
        interview.updated_at = datetime.now()
        
        return interview


class InterviewTracker:
    """Main class for tracking interviews."""
    
    def __init__(self, db):
        self.db = db
        self.prep = InterviewPrep()
        self.scheduler = InterviewScheduler()
    
    def create_interview(
        self,
        app_id: str,
        interview_type: InterviewType,
        scheduled_at: datetime,
        **kwargs
    ) -> Interview:
        """Create and save a new interview."""
        app = self.db.get_application(app_id)
        if not app:
            raise ValueError(f"Application not found: {app_id}")
        
        interview = self.scheduler.schedule_interview(
            app, interview_type, scheduled_at, **kwargs
        )
        
        self.db.save_interview(interview)
        
        reminders = self.scheduler.create_reminders(interview)
        for event in reminders:
            self.db.save_calendar_event(event)
        
        return interview
    
    def get_interview_prep(
        self,
        interview_id: str,
        resume: Resume
    ) -> dict:
        """Get full preparation for an interview."""
        
        interview = self.db.get_interview(interview_id)
        if not interview:
            return {}
        
        app = self.db.get_application(interview.application_id)
        if not app:
            return {}
        
        job = self.db.get_job(app.job.id)
        
        prep_questions = self.prep.generate_questions(
            job, resume, interview.interview_type
        )
        
        questions_to_ask = self.prep.generate_questions_to_ask(
            job, interview.interview_type
        )
        
        prep_summary = self.prep.generate_prep_summary(
            job, resume, interview
        )
        
        return {
            "interview": interview,
            "job": job,
            "company": app.job.company,
            "questions": prep_questions,
            "questions_to_ask": questions_to_ask,
            "prep_summary": prep_summary,
        }
    
    def complete_interview(
        self,
        interview_id: str,
        questions_asked: List[str] = None,
        answers_provided: List[str] = None,
        feedback: str = "",
        rating: int = 0,
        follow_up_items: List[str] = None
    ) -> Interview:
        """Mark interview as complete and add notes."""
        
        interview = self.db.get_interview(interview_id)
        if not interview:
            raise ValueError(f"Interview not found: {interview_id}")
        
        interview = self.scheduler.add_notes_after(
            interview, questions_asked, answers_provided,
            feedback, rating, follow_up_items
        )
        
        self.db.save_interview(interview)
        
        return interview
    
    def get_upcoming(self, days: int = 7) -> List[dict]:
        """Get upcoming interviews with prep info."""
        interviews = self.db.get_upcoming_interviews(days)
        
        result = []
        for interview in interviews:
            app = self.db.get_application(interview.application_id)
            if app:
                result.append({
                    "interview": interview,
                    "application": app,
                    "job_title": app.job.title,
                    "company": app.job.company,
                    "scheduled_at": interview.scheduled_at,
                    "days_until": (interview.scheduled_at - datetime.now()).days,
                })
        
        return result
