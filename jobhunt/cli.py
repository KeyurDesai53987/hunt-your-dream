#!/usr/bin/env python3
"""
Job Hunt CLI - Automated job hunting, interviews, and outreach.

Usage:
    # Job searching
    jobhunt search "software engineer" --location "Remote"
    jobhunt scrape "https://linkedin.com/jobs/view/123"
    
    # Applications
    jobhunt tailor <job_id> --show
    jobhunt apply <job_id>
    jobhunt status -v
    
    # Interviews
    jobhunt interview schedule <app_id> --type technical
    jobhunt interview prep <interview_id>
    jobhunt interview complete <interview_id>
    
    # Emails
    jobhunt email cold <contact_id> --job-id <job_id>
    jobhunt email followup <email_id>
    jobhunt email thank-you <app_id>
    jobhunt email send <email_id>
    
    # Contacts
    jobhunt contact add
    jobhunt contact list
    jobhunt contact search "company name"
    
    # Calendar
    jobhunt calendar
    jobhunt calendar --days 30
"""

import argparse
import json
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from .database import JobHuntDB
from .models import (
    JobListing, Resume, Application, ApplicationStatus, JobSource,
    Contact, Interview, InterviewType, InterviewStatus,
    Email, EmailType, EmailStatus, CalendarEvent
)
from .scraper import JobScraper
from .resume_tailor import ResumeTailor


def cmd_search(args):
    """Search for jobs on job boards."""
    scraper = JobScraper()
    
    source = JobSource.LINKEDIN if args.source == "linkedin" else JobSource.INDEED
    jobs = scraper.search_jobs(args.query, source, args.location, args.limit)
    scraper.close()
    
    if not jobs:
        print("No jobs found.")
        return
    
    db = JobHuntDB()
    
    print(f"\nFound {len(jobs)} jobs:\n")
    for i, job in enumerate(jobs, 1):
        db.save_job(job)
        print(f"{i}. {job.title}")
        print(f"   {job.company} | {job.location}")
        print(f"   {job.url}")
        print()


def cmd_scrape(args):
    """Scrape a job listing from URL."""
    scraper = JobScraper()
    job = scraper.scrape_url(args.url)
    scraper.close()
    
    if not job:
        print("Failed to scrape job listing.")
        return
    
    db = JobHuntDB()
    db.save_job(job)
    
    print(f"\nSaved job: {job.title}")
    print(f"Company: {job.company}")
    print(f"Location: {job.location}")
    print(f"URL: {job.url}")
    print(f"ID: {job.id}")
    
    if args.save_json:
        with open("job_details.json", "w") as f:
            json.dump({
                "id": job.id,
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "url": job.url,
                "description": job.description[:1000]
            }, f, indent=2)
        print("\nSaved to job_details.json")


def cmd_tailor(args):
    """Tailor resume for a job."""
    db = JobHuntDB()
    resume = db.get_resume()
    
    if not resume:
        print("No resume found. Run: jobhunt resume")
        return
    
    job = db.get_job(args.job_id)
    if not job:
        print(f"Job not found: {args.job_id}")
        return
    
    tailor = ResumeTailor()
    
    print(f"\nTailoring resume for: {job.title} at {job.company}...")
    tailored = tailor.tailor_resume(resume, job)
    
    resume_path = tailor.save_resume(tailored, job, format=args.format)
    cover_letter = tailor.generate_cover_letter(resume, job)
    letter_path = tailor.save_cover_letter(cover_letter, job)
    
    app = Application(
        id=f"app_{job.id[:8]}",
        job=job,
        status=ApplicationStatus.TAILORED,
        tailored_resume_path=resume_path,
        cover_letter_path=letter_path
    )
    db.save_application(app)
    
    print(f"\nTailored resume saved: {resume_path}")
    print(f"Cover letter saved: {letter_path}")
    
    if args.show:
        print("\n--- TAILORED RESUME ---")
        print(tailor._resume_to_markdown(tailored))
        print("\n--- COVER LETTER ---")
        print(cover_letter)


def cmd_apply(args):
    """Apply to a job (fills form in browser)."""
    try:
        from .form_filler import FormFiller
    except ImportError:
        print("Playwright not installed. Run: pip install playwright && playwright install chromium")
        return
    
    db = JobHuntDB()
    resume = db.get_resume()
    
    if not resume:
        print("No resume found. Run: jobhunt resume")
        return
    
    job = db.get_job(args.job_id)
    if not job:
        print(f"Job not found: {args.job_id}")
        return
    
    print(f"\nApplying to: {job.title} at {job.company}")
    
    if not args.yes:
        confirm = input("Open browser to fill application? (y/n): ")
        if confirm.lower() != "y":
            return
    
    with FormFiller(headless=False) as filler:
        def progress(msg):
            print(f"  {msg}")
        
        result = filler.fill_application(job.url, resume, job, progress)
        
        if result.get("success"):
            print(f"\nFilled {result.get('filled', 0)} fields")
            
            if args.auto_submit:
                print("Submitting form...")
                if filler.submit_form():
                    print("Form submitted!")
                    app = db.get_applications()
                    for a in app:
                        if a.job.id == job.id:
                            a.status = ApplicationStatus.APPLIED
                            db.save_application(a)
                            break
            else:
                print("\nReview the form and submit manually.")
                filler.take_screenshot("application_form.png")
                print("Screenshot saved: application_form.png")
        else:
            print(f"Error: {result.get('error')}")


def cmd_status(args):
    """Show application status."""
    db = JobHuntDB()
    stats = db.get_stats()
    
    print(f"\n{'='*50}")
    print("JOB HUNT STATUS")
    print(f"{'='*50}")
    print(f"\nApplications: {stats.get('total_applications', 0)}")
    print("\nBy status:")
    for status, count in stats.get("applications_by_status", {}).items():
        emoji = {"applied": "✅", "interviewing": "🎯", "rejected": "❌", "offer": "🎉", "saved": "📋"}.get(status, "•")
        print(f"  {emoji} {status}: {count}")
    
    print(f"\nInterviews: {stats.get('total_interviews', 0)} total")
    print(f"  📅 Upcoming: {stats.get('upcoming_interviews', 0)}")
    print(f"\nEmails Sent: {stats.get('total_emails_sent', 0)}")
    print(f"Contacts: {stats.get('total_contacts', 0)}")
    
    if args.verbose:
        apps = db.get_applications(limit=20)
        print("\n" + "="*50)
        print("RECENT APPLICATIONS")
        print("="*50)
        for app in apps[:10]:
            days = app.days_since_applied()
            print(f"\n[{app.status.value}] {app.job.title}")
            print(f"  {app.job.company} | {app.job.location}")
            print(f"  Applied {days} days ago" if app.applied_at else "  Not applied yet")


def cmd_resume(args):
    """Setup or edit resume."""
    db = JobHuntDB()
    
    if args.file:
        with open(args.file) as f:
            data = json.load(f)
        resume = Resume.from_dict(data)
    else:
        print("\nEnter your resume information:")
        resume = Resume(
            name=input("Full name: ").strip(),
            email=input("Email: ").strip(),
            phone=input("Phone: ").strip(),
            location=input("Location: ").strip(),
            summary=input("Professional summary: ").strip(),
            linkedin_url=input("LinkedIn URL (optional): ").strip(),
            github_url=input("GitHub URL (optional): ").strip(),
        )
        
        print("\nExperience (press Enter on empty line to finish):")
        resume.experience = []
        while True:
            title = input("  Job title (or Enter to finish): ").strip()
            if not title:
                break
            company = input("  Company: ").strip()
            dates = input("  Dates: ").strip()
            bullets = []
            while True:
                bullet = input("    Bullet point (or Enter): ").strip()
                if not bullet:
                    break
                bullets.append(bullet)
            resume.experience.append({
                "title": title, "company": company,
                "dates": dates, "bullets": bullets
            })
        
        print("\nEducation (press Enter on empty line to finish):")
        resume.education = []
        while True:
            degree = input("  Degree (or Enter to finish): ").strip()
            if not degree:
                break
            school = input("  School: ").strip()
            dates = input("  Dates: ").strip()
            resume.education.append({
                "degree": degree, "school": school, "dates": dates
            })
        
        skills = input("\nSkills (comma-separated): ").strip()
        resume.skills = [s.strip() for s in skills.split(",") if s.strip()]
    
    db.save_resume(resume)
    print("\nResume saved!")


def cmd_parse_resume(args):
    """Parse a PDF resume file."""
    from .parser import ResumeParser
    
    parser = ResumeParser()
    
    print(f"\nParsing: {args.file}")
    resume = parser.parse_file(args.file)
    
    if not resume:
        print("Failed to parse resume")
        return
    
    print("\n--- EXTRACTED DATA ---")
    print(f"Name: {resume.name}")
    print(f"Email: {resume.email}")
    print(f"Phone: {resume.phone}")
    print(f"Location: {resume.location}")
    print(f"LinkedIn: {resume.linkedin_url}")
    print(f"\nSummary: {resume.summary}")
    print(f"\nSkills ({len(resume.skills)}): {', '.join(resume.skills[:10])}")
    print(f"\nExperience ({len(resume.experience)} positions):")
    for exp in resume.experience[:3]:
        print(f"  - {exp.get('title', 'N/A')} at {exp.get('company', 'N/A')}")
    print(f"\nEducation ({len(resume.education)}):")
    for edu in resume.education:
        print(f"  - {edu.get('degree', 'N/A')} from {edu.get('school', 'N/A')}")
    
    if args.save:
        db = JobHuntDB()
        db.save_resume(resume)
        print("\n✓ Resume saved to database!")
    
    if args.show_text:
        print("\n--- RAW TEXT ---")
        print(parser.get_raw_text()[:2000])


def cmd_contact(args):
    """Manage contacts."""
    db = JobHuntDB()
    
    if args.subcommand == "add":
        print("\nAdd a new contact:")
        contact = Contact(
            id=str(uuid.uuid4()),
            name=input("Name: ").strip(),
            email=input("Email: ").strip(),
            title=input("Title: ").strip(),
            company=input("Company: ").strip(),
            linkedin_url=input("LinkedIn URL: ").strip(),
            phone=input("Phone: ").strip(),
            notes=input("Notes: ").strip(),
            source=input("How did you meet?: ").strip(),
        )
        db.save_contact(contact)
        print(f"\nContact saved: {contact.name}")
    
    elif args.subcommand == "list":
        contacts = db.get_contacts()
        print(f"\n{len(contacts)} contacts:\n")
        for c in contacts:
            print(f"• {c.name} - {c.title or 'No title'}")
            print(f"  {c.company or 'No company'} | {c.email or 'No email'}")
            print()
    
    elif args.subcommand == "search":
        contacts = db.get_contacts(company=args.query)
        print(f"\nFound {len(contacts)} contacts:\n")
        for c in contacts:
            print(f"• {c.name} - {c.title or 'No title'} @ {c.company or 'No company'}")
            print(f"  {c.email or 'No email'}")
            print()


def cmd_interview(args):
    """Manage interviews."""
    db = JobHuntDB()
    resume = db.get_resume()
    
    if args.subcommand == "schedule":
        app = db.get_application(args.app_id)
        if not app:
            print(f"Application not found: {args.app_id}")
            return
        
        interview_type = InterviewType(args.interview_type)
        
        date_str = input("Date (YYYY-MM-DD): ").strip()
        time_str = input("Time (HH:MM): ").strip()
        scheduled_at = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        
        interviewers = []
        while True:
            name = input("Interviewer name (Enter to finish): ").strip()
            if not name:
                break
            interviewers.append(name)
        
        meeting_link = input("Meeting link (optional): ").strip()
        
        interview = Interview(
            id=str(uuid.uuid4()),
            application_id=args.app_id,
            interview_type=interview_type,
            scheduled_at=scheduled_at,
            interviewer_names=interviewers,
            meeting_link=meeting_link,
        )
        db.save_interview(interview)
        
        app.status = ApplicationStatus.INTERVIEWING
        db.save_application(app)
        
        print(f"\nInterview scheduled!")
        print(f"  Type: {interview_type.value}")
        print(f"  Date: {scheduled_at.strftime('%A, %B %d at %I:%M %p')}")
        print(f"  ID: {interview.id}")
    
    elif args.subcommand == "prep":
        interview = db.get_interview(args.interview_id)
        if not interview:
            print(f"Interview not found: {args.interview_id}")
            return
        
        app = db.get_application(interview.application_id)
        if not app:
            print("Application not found")
            return
        
        job = db.get_job(app.job.id)
        
        print(f"\n{'='*50}")
        print(f"INTERVIEW PREP")
        print(f"{'='*50}")
        print(f"\n{app.job.title} at {app.job.company}")
        print(f"Type: {interview.interview_type.value.replace('_', ' ').title()}")
        print(f"Scheduled: {interview.scheduled_at.strftime('%A, %B %d at %I:%M %p')}")
        
        if resume:
            try:
                from .interviews import InterviewPrep
                prep = InterviewPrep()
                
                print("\n" + "-"*40)
                print("LIKELY QUESTIONS")
                print("-"*40)
                questions = prep.generate_questions(job, resume, interview.interview_type)
                for i, q in enumerate(questions[:10], 1):
                    print(f"{i}. {q}")
                
                print("\n" + "-"*40)
                print("QUESTIONS TO ASK")
                print("-"*40)
                questions_to_ask = prep.generate_questions_to_ask(job, interview.interview_type)
                for i, q in enumerate(questions_to_ask, 1):
                    print(f"{i}. {q}")
            
            except ImportError:
                print("\nInstall ollama for AI-generated prep")
        
        if args.save:
            filepath = Path(f"~/.maya/interview_prep_{args.interview_id}.txt").expanduser()
            filepath.write_text(f"Interview Prep for {app.job.title}\n")
            print(f"\nPrep saved to: {filepath}")
    
    elif args.subcommand == "complete":
        interview = db.get_interview(args.interview_id)
        if not interview:
            print(f"Interview not found: {args.interview_id}")
            return
        
        print("\nRecord interview notes:")
        questions = []
        while True:
            q = input("  Question asked (Enter to finish): ").strip()
            if not q:
                break
            questions.append(q)
        
        feedback = input("\nOverall feedback: ").strip()
        
        try:
            rating = int(input("Rating (1-5): ").strip())
        except ValueError:
            rating = 3
        
        follow_up = []
        while True:
            item = input("Follow-up item (Enter to finish): ").strip()
            if not item:
                break
            follow_up.append(item)
        
        interview.questions_asked = questions
        interview.feedback = feedback
        interview.rating = rating
        interview.follow_up_items = follow_up
        interview.status = InterviewStatus.COMPLETED
        interview.updated_at = datetime.now()
        
        db.save_interview(interview)
        print("\nInterview marked as complete!")
        
        if args.next_interview:
            print("\nSchedule next interview?")
            next_type = input("Type (technical/behavioral/hr_round/final_round): ").strip() or "hr_round"
            date_str = input("Date (YYYY-MM-DD): ").strip()
            time_str = input("Time (HH:MM): ").strip()
            
            scheduled_at = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            
            next_interview = Interview(
                id=str(uuid.uuid4()),
                application_id=interview.application_id,
                interview_type=InterviewType(next_type),
                scheduled_at=scheduled_at,
            )
            db.save_interview(next_interview)
            print(f"\nNext interview scheduled: {next_interview.id}")
    
    elif args.subcommand == "upcoming":
        interviews = db.get_upcoming_interviews()
        print(f"\nUpcoming interviews ({len(interviews)}):\n")
        for i in interviews:
            app = db.get_application(i.application_id)
            if app:
                days_until = (i.scheduled_at - datetime.now()).days
                print(f"• {i.scheduled_at.strftime('%b %d %I:%M %p')} - {app.job.title}")
                print(f"  {app.job.company} | {i.interview_type.value.replace('_', ' ').title()}")
                if days_until == 0:
                    print(f"  TODAY!")
                elif days_until == 1:
                    print(f"  Tomorrow")
                else:
                    print(f"  In {days_until} days")
                print()


def cmd_email(args):
    """Manage emails."""
    db = JobHuntDB()
    resume = db.get_resume()
    
    if not resume:
        print("No resume found. Run: jobhunt resume")
        return
    
    if args.subcommand == "cold":
        contact = db.get_contact(args.contact_id)
        if not contact:
            print(f"Contact not found: {args.contact_id}")
            return
        
        job = db.get_job(args.job_id) if args.job_id else None
        
        try:
            from .emailer import EmailComposer
            composer = EmailComposer()
            
            email = composer.generate_cold_outreach(resume, contact, job)
            
            print(f"\n{'='*50}")
            print("COLD OUTREACH EMAIL")
            print(f"{'='*50}")
            print(f"\nTo: {email.recipient_email}")
            print(f"Subject: {email.subject}")
            print(f"\n{email.body}\n")
            
            db.save_email(email)
            print(f"Email saved: {email.id}")
            
            if args.edit:
                print("\nEdit the email above and paste it back:")
                email.body = input().strip()
                db.save_email(email)
        
        except ImportError:
            print("Install dependencies: pip install ollama")
    
    elif args.subcommand == "followup":
        original = db.get_email(args.email_id)
        if not original:
            print(f"Email not found: {args.email_id}")
            return
        
        try:
            from .emailer import EmailComposer
            composer = EmailComposer()
            
            email = composer.generate_follow_up(resume, original)
            
            print(f"\n{'='*50}")
            print("FOLLOW-UP EMAIL")
            print(f"{'='*50}")
            print(f"\nSubject: {email.subject}")
            print(f"\n{email.body}\n")
            
            db.save_email(email)
            print(f"Email saved: {email.id}")
        
        except ImportError:
            print("Install dependencies: pip install ollama")
    
    elif args.subcommand == "thankyou":
        app = db.get_application(args.app_id)
        if not app:
            print(f"Application not found: {args.app_id}")
            return
        
        interview = db.get_interviews(application_id=args.app_id)
        if not interview:
            print("No interviews found for this application")
            return
        
        latest_interview = interview[0]
        
        try:
            from .emailer import EmailComposer
            composer = EmailComposer()
            
            email = composer.generate_thank_you(
                resume,
                latest_interview.interview_type.value,
                app.job.company,
                latest_interview.interviewer_names,
                latest_interview.questions_asked[:3] if latest_interview.questions_asked else [],
                latest_interview.answers_provided[:2] if latest_interview.answers_provided else []
            )
            
            print(f"\n{'='*50}")
            print("THANK YOU EMAIL")
            print(f"{'='*50}")
            print(f"\nSubject: {email.subject}")
            print(f"\n{email.body}\n")
            
            db.save_email(email)
            print(f"Email saved: {email.id}")
        
        except ImportError:
            print("Install dependencies: pip install ollama")
    
    elif args.subcommand == "send":
        email = db.get_email(args.email_id)
        if not email:
            print(f"Email not found: {args.email_id}")
            return
        
        recipient = input(f"Send to {email.recipient_email}? (y/n): ")
        if recipient.lower() != "y":
            return
        
        try:
            from .emailer import EmailSender
            sender = EmailSender()
            
            sender_email = input("Your email: ").strip()
            sender_password = input("Your password/App password: ").strip()
            
            if sender.send(email, sender_email, sender_password):
                db.save_email(email)
                print("Email sent!")
            else:
                print("Failed to send email")
        
        except ImportError:
            print("Install dependencies for SMTP")
    
    elif args.subcommand == "list":
        emails = db.get_emails(limit=50)
        print(f"\n{len(emails)} emails:\n")
        for e in emails[:20]:
            status_icon = {"draft": "📝", "sent": "✅", "replied": "💬", "failed": "❌"}.get(e.status.value, "•")
            print(f"{status_icon} [{e.email_type.value}] {e.subject}")
            print(f"   To: {e.recipient_email} | {e.recipient_name or 'No name'}")
            if e.sent_at:
                print(f"   Sent: {e.sent_at.strftime('%b %d')}")
            print()


def cmd_calendar(args):
    """Show calendar events."""
    db = JobHuntDB()
    
    days = args.days or 7
    events = db.get_upcoming_events(days)
    
    print(f"\n{'='*50}")
    print(f"CALENDAR - NEXT {days} DAYS")
    print(f"{'='*50}\n")
    
    if not events:
        print("No upcoming events")
        return
    
    for event in events:
        print(f"📅 {event.start_time.strftime('%b %d %I:%M %p')}")
        print(f"   {event.title}")
        if event.description:
            print(f"   {event.description}")
        if event.meeting_link:
            print(f"   Link: {event.meeting_link}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Job Hunt - Automated job hunting")
    parser.add_argument("--version", action="version", version="Job Hunt 2.0")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    search_parser = subparsers.add_parser("search", help="Search for jobs")
    search_parser.add_argument("query", help="Job search query")
    search_parser.add_argument("--location", "-l", default="Remote")
    search_parser.add_argument("--source", "-s", default="linkedin", choices=["linkedin", "indeed"])
    search_parser.add_argument("--limit", type=int, default=10)

    scrape_parser = subparsers.add_parser("scrape", help="Scrape job from URL")
    scrape_parser.add_argument("url", help="Job listing URL")
    scrape_parser.add_argument("--save-json", action="store_true")

    tailor_parser = subparsers.add_parser("tailor", help="Tailor resume for job")
    tailor_parser.add_argument("job_id", help="Job ID")
    tailor_parser.add_argument("--format", "-f", default="markdown", choices=["json", "markdown", "txt"])
    tailor_parser.add_argument("--show", action="store_true")

    apply_parser = subparsers.add_parser("apply", help="Apply to job via browser")
    apply_parser.add_argument("job_id", help="Job ID")
    apply_parser.add_argument("--yes", "-y", action="store_true")
    apply_parser.add_argument("--auto-submit", action="store_true")

    status_parser = subparsers.add_parser("status", help="Show status")
    status_parser.add_argument("--verbose", "-v", action="store_true")

    resume_parser = subparsers.add_parser("resume", help="Setup resume")
    resume_parser.add_argument("--file", "-f")

    parse_parser = subparsers.add_parser("parse", help="Parse PDF resume")
    parse_parser.add_argument("file", help="Path to PDF resume")
    parse_parser.add_argument("--save", "-s", action="store_true", help="Save to database")
    parse_parser.add_argument("--show-text", action="store_true", help="Show raw text")

    contact_parser = subparsers.add_parser("contact", help="Manage contacts")
    contact_subparsers = contact_parser.add_subparsers(dest="subcommand")
    contact_subparsers.add_parser("add", help="Add contact")
    contact_subparsers.add_parser("list", help="List contacts")
    contact_search = contact_subparsers.add_parser("search", help="Search contacts")
    contact_search.add_argument("query", help="Search term")

    interview_parser = subparsers.add_parser("interview", help="Manage interviews")
    interview_subparsers = interview_parser.add_subparsers(dest="subcommand")
    
    interview_schedule = interview_subparsers.add_parser("schedule", help="Schedule interview")
    interview_schedule.add_argument("app_id", help="Application ID")
    interview_schedule.add_argument("--type", "-t", default="behavioral", 
                                   choices=["phone_screen", "technical", "behavioral", "hr_round", "final_round", "onsite"])
    
    interview_prep = interview_subparsers.add_parser("prep", help="Get interview prep")
    interview_prep.add_argument("interview_id", help="Interview ID")
    interview_prep.add_argument("--save", "-s", action="store_true")
    
    interview_complete = interview_subparsers.add_parser("complete", help="Complete interview")
    interview_complete.add_argument("interview_id", help="Interview ID")
    interview_complete.add_argument("--next-interview", "-n", action="store_true")
    
    interview_subparsers.add_parser("upcoming", help="Show upcoming interviews")

    email_parser = subparsers.add_parser("email", help="Manage emails")
    email_subparsers = email_parser.add_subparsers(dest="subcommand")
    
    email_cold = email_subparsers.add_parser("cold", help="Generate cold outreach")
    email_cold.add_argument("contact_id", help="Contact ID")
    email_cold.add_argument("--job-id", help="Job ID")
    email_cold.add_argument("--edit", "-e", action="store_true")
    
    email_followup = email_subparsers.add_parser("followup", help="Generate follow-up")
    email_followup.add_argument("email_id", help="Original email ID")
    
    email_thankyou = email_subparsers.add_parser("thankyou", help="Generate thank you")
    email_thankyou.add_argument("app_id", help="Application ID")
    
    email_send = email_subparsers.add_parser("send", help="Send email")
    email_send.add_argument("email_id", help="Email ID")
    
    email_subparsers.add_parser("list", help="List emails")

    calendar_parser = subparsers.add_parser("calendar", help="Show calendar")
    calendar_parser.add_argument("--days", "-d", type=int)

    args = parser.parse_args()

    if args.command == "search":
        cmd_search(args)
    elif args.command == "scrape":
        cmd_scrape(args)
    elif args.command == "tailor":
        cmd_tailor(args)
    elif args.command == "apply":
        cmd_apply(args)
    elif args.command == "status":
        cmd_status(args)
    elif args.command == "resume":
        cmd_resume(args)
    elif args.command == "parse":
        cmd_parse_resume(args)
    elif args.command == "contact":
        cmd_contact(args)
    elif args.command == "interview":
        cmd_interview(args)
    elif args.command == "email":
        cmd_email(args)
    elif args.command == "calendar":
        cmd_calendar(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
