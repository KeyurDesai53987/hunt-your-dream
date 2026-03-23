#!/usr/bin/env python3
"""
Email module - Compose, generate, and send job hunt emails.
"""

import json
import smtplib
import uuid
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Optional

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

from .models import Email, EmailType, EmailStatus, Resume, Contact, JobListing


class EmailComposer:
    def __init__(self, model: str = "llama3"):
        self.model = model
    
    def generate_cold_outreach(
        self,
        resume: Resume,
        contact: Contact,
        job: Optional[JobListing] = None,
        context: str = ""
    ) -> Email:
        """Generate a cold outreach email."""
        
        prompt = f"""Write a professional cold outreach email for job networking.

YOUR BACKGROUND:
{self._format_resume_summary(resume)}

CONTACT INFO:
Name: {contact.name}
Title: {contact.title}
Company: {contact.company}

JOB CONTEXT (if applicable):
{job.title if job else "Any relevant position"} at {contact.company if contact.company else "their company"}

CONTEXT:
{context}

Write a concise, engaging cold email (150-200 words) that:
- Has a compelling subject line
- Introduces yourself naturally
- Shows genuine interest in the person/company
- Mentions something specific about them
- Has a clear, low-pressure call to action
- Is warm and professional

Return ONLY valid JSON:
{{
    "subject": "Email subject line",
    "body": "Full email body with proper line breaks"
}}
"""
        
        subject, body = self._generate_with_llm(prompt)
        
        email = Email(
            id=str(uuid.uuid4()),
            recipient_email=contact.email,
            recipient_name=contact.name,
            email_type=EmailType.COLD_OUTREACH,
            subject=subject,
            body=body,
            contact_id=contact.id,
            job_id=job.id if job else None,
        )
        
        return email
    
    def generate_follow_up(
        self,
        resume: Resume,
        original_email: Email,
        context: str = "Following up on a previous email"
    ) -> Email:
        """Generate a follow-up email."""
        
        prompt = f"""Write a follow-up email for a job application or networking email.

YOUR BACKGROUND:
{self._format_resume_summary(resume)}

ORIGINAL EMAIL:
Subject: {original_email.subject}
Body: {original_email.body[:500]}

FOLLOW-UP CONTEXT:
{context}

Write a brief, professional follow-up (100-150 words) that:
- Has a subject line referencing the original
- Is friendly but not pushy
- Restates your interest
- Adds something new/value if possible
- Has a gentle call to action
- Leaves a positive impression either way

Return ONLY valid JSON:
{{
    "subject": "Follow-up subject line",
    "body": "Follow-up email body"
}}
"""
        
        subject, body = self._generate_with_llm(prompt)
        
        email = Email(
            id=str(uuid.uuid4()),
            recipient_email=original_email.recipient_email,
            recipient_name=original_email.recipient_name,
            email_type=EmailType.FOLLOW_UP,
            subject=f"Re: {original_email.subject}" if not original_email.subject.startswith("Re:") else original_email.subject,
            body=body,
            contact_id=original_email.contact_id,
            job_id=original_email.job_id,
            application_id=original_email.application_id,
            thread_id=original_email.thread_id or original_email.id,
        )
        
        return email
    
    def generate_thank_you(
        self,
        resume: Resume,
        interview_type: str,
        company: str,
        interviewers: list[str],
        key_points: list[str],
        questions_answered: list[str]
    ) -> Email:
        """Generate a thank you email after an interview."""
        
        prompt = f"""Write a post-interview thank you email.

YOUR BACKGROUND:
{self._format_resume_summary(resume)}

INTERVIEW DETAILS:
Type: {interview_type}
Company: {company}
Interviewers: {', '.join(interviewers) if interviewers else 'the team'}

KEY DISCUSSION POINTS:
{chr(10).join(f"- {p}" for p in key_points[:3])}

QUESTIONS YOU ANSWERED WELL:
{chr(10).join(f"- {q}" for q in questions_answered[:2])}

Write a warm, genuine thank you email (150-200 words) that:
- Thanks them for their time
- References specific things discussed
- Reinforces your enthusiasm for the role
- Adds a relevant point you may have missed
- Keeps it brief and memorable
- Feels personal, not templated

Return ONLY valid JSON:
{{
    "subject": "Thank You - {interview_type.title()} Interview at {company}",
    "body": "Email body"
}}
"""
        
        subject, body = self._generate_with_llm(prompt)
        
        email = Email(
            id=str(uuid.uuid4()),
            recipient_email="",
            recipient_name=", ".join(interviewers) if interviewers else "",
            email_type=EmailType.THANK_YOU,
            subject=subject,
            body=body,
        )
        
        return email
    
    def generate_rejection_response(
        self,
        resume: Resume,
        company: str,
        position: str
    ) -> Email:
        """Generate a response to a job rejection."""
        
        prompt = f"""Write a gracious response to a job rejection email.

YOUR BACKGROUND:
{self._format_resume_summary(resume)}

COMPANY: {company}
POSITION: {position}

Write a brief, professional response (50-100 words) that:
- Thanks them for the opportunity
- Expresses genuine appreciation for their time
- Leaves the door open for future opportunities
- Is warm but not overly emotional
- Could lead to future networking

Return ONLY valid JSON:
{{
    "subject": "Re: Application for {position}",
    "body": "Response body"
}}
"""
        
        subject, body = self._generate_with_llm(prompt)
        
        return Email(
            id=str(uuid.uuid4()),
            recipient_email="",
            recipient_name="",
            email_type=EmailType.REJECTION_RESPONSE,
            subject=subject,
            body=body,
        )
    
    def generate_interview_reminder(
        self,
        resume: Resume,
        company: str,
        position: str,
        interview_time: datetime,
        meeting_link: str = ""
    ) -> Email:
        """Generate a confirmation/reminder email for an interview."""
        
        time_str = interview_time.strftime("%A, %B %d at %I:%M %p")
        
        body = f"""Hi,

I wanted to confirm our upcoming interview:

Position: {position}
Company: {company}
Date & Time: {time_str}
{f'Meeting Link: {meeting_link}' if meeting_link else ''}

I'm looking forward to speaking with you!

Best regards,
{resume.name}
{resume.email}
{resume.phone}
"""
        
        return Email(
            id=str(uuid.uuid4()),
            recipient_email="",
            recipient_name="",
            email_type=EmailType.INTERVIEW_CONFIRM,
            subject=f"Interview Confirmation - {position} at {company}",
            body=body,
        )
    
    def _generate_with_llm(self, prompt: str) -> tuple[str, str]:
        """Generate email content using LLM."""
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
                
                data = json.loads(content.strip())
                return data.get("subject", ""), data.get("body", "")
                
            except Exception as e:
                print(f"LLM generation failed: {e}")
        
        return "Follow up", "Thank you for your time."
    
    def _format_resume_summary(self, resume: Resume) -> str:
        """Format resume for LLM prompt."""
        skills = ", ".join(resume.skills[:10]) if resume.skills else "various skills"
        
        summary_parts = [
            f"Name: {resume.name}",
            f"Background: {resume.summary}" if resume.summary else "",
            f"Top Skills: {skills}",
            f"Experience: {len(resume.experience)} positions",
        ]
        
        if resume.experience:
            latest = resume.experience[0]
            summary_parts.append(f"Current/Recent: {latest.get('title', '')} at {latest.get('company', '')}")
        
        return "\n".join(p for p in summary_parts if p)


class EmailSender:
    def __init__(self, smtp_host: str = "smtp.gmail.com", smtp_port: int = 587):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
    
    def configure(self, email: str, password: str):
        """Configure SMTP credentials."""
        self.email = email
        self.password = password
    
    def send(self, email: Email, from_email: str = None, from_password: str = None) -> bool:
        """Send an email via SMTP."""
        if from_email and from_password:
            self.configure(from_email, from_password)
        
        if not hasattr(self, 'email') or not hasattr(self, 'password'):
            print("SMTP not configured. Set email and password.")
            return False
        
        try:
            msg = MIMEMultipart()
            msg['From'] = self.email
            msg['To'] = email.recipient_email
            msg['Subject'] = email.subject
            
            msg.attach(MIMEText(email.body, 'plain'))
            
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.email, self.password)
                server.send_message(msg)
            
            email.status = EmailStatus.SENT
            email.sent_at = datetime.now()
            return True
            
        except Exception as e:
            print(f"Failed to send email: {e}")
            email.status = EmailStatus.FAILED
            return False
    
    def save_email_template(self, email: Email, templates_dir: str = "~/.maya/email_templates"):
        """Save email as a template for reuse."""
        templates_dir = Path(templates_dir).expanduser()
        templates_dir.mkdir(parents=True, exist_ok=True)
        
        template_type = email.email_type.value
        filepath = templates_dir / f"{template_type}_{email.id[:8]}.json"
        
        with open(filepath, "w") as f:
            json.dump(email.to_dict(), f, indent=2)
        
        return str(filepath)
    
    def load_email_template(self, filepath: str) -> Optional[Email]:
        """Load an email template."""
        with open(Path(filepath)) as f:
            data = json.load(f)
            return Email.from_dict(data)
    
    def get_default_templates(self) -> dict[str, str]:
        """Get default email templates."""
        return {
            "cold_outreach": """Subject: Connection Request - {job_title} at {company}

Hi {contact_name},

I came across your profile and was impressed by your experience at {company}. 
I'm currently exploring opportunities in {field} and would love to connect.

Would you be open to a brief chat? I'd appreciate any insights you could 
share about the industry and your experience.

Thanks for your time!

Best regards,
{name}
{email}""",

            "follow_up": """Subject: Following Up - {job_title}

Hi {contact_name},

I wanted to follow up on my previous email regarding the {job_title} position 
at {company}. I'm still very interested in the opportunity and would love to 
discuss how my skills could contribute to your team.

Let me know if you have any questions!

Best,
{name}""",

            "thank_you": """Subject: Thank You - {interview_type} Interview

Hi {interviewer_name},

Thank you for taking the time to meet with me today about the {job_title} 
position at {company}. I enjoyed learning more about the role and your team.

Our conversation reinforced my enthusiasm for this opportunity. I'm excited 
about the possibility of contributing to {specific_topic_discussed}.

Please don't hesitate to reach out if you need any additional information.

Best regards,
{name}""",
        }
