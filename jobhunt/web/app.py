#!/usr/bin/env python3
"""
Job Hunt Web App - Flask-based web interface for job hunting.
"""

import os
import sys
import uuid
import tempfile
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template, request, jsonify, redirect, url_for, send_file
from jinja2 import Environment, FileSystemLoader

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from jobhunt.database_pg import JobHuntDB
    db = JobHuntDB()
except Exception as e:
    print(f"PostgreSQL not available, falling back to SQLite: {e}")
    from jobhunt.database import JobHuntDB
    db = JobHuntDB()

from jobhunt.models import (
    ApplicationStatus, JobSource, InterviewType, EmailType, EmailStatus, InterviewStatus
)

app = Flask(__name__, 
           template_folder='templates',
           static_folder='static')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')

db = JobHuntDB()


@app.route('/')
def index():
    stats = db.get_stats()
    upcoming_interviews = db.get_upcoming_interviews(7)
    recent_apps = db.get_applications(limit=5)
    pending_emails = db.get_pending_emails()
    
    return render_template('index.html',
        stats=stats,
        upcoming_interviews=upcoming_interviews,
        recent_apps=recent_apps,
        pending_emails=pending_emails,
        ApplicationStatus=ApplicationStatus,
        InterviewStatus=InterviewStatus
    )


@app.route('/jobs')
def jobs():
    job_list = db.get_jobs(limit=100)
    return render_template('jobs.html', jobs=job_list)


@app.route('/api/job', methods=['POST'])
def create_job():
    """Save a job to the database."""
    data = request.json
    import uuid
    
    from jobhunt.models import JobListing, JobSource
    
    source = JobSource(data.get('source', 'direct'))
    job = JobListing(
        id=data.get('id') or str(uuid.uuid4()),
        title=data.get('title', ''),
        company=data.get('company', ''),
        location=data.get('location', ''),
        url=data.get('url', ''),
        source=source,
        description=data.get('description', '')
    )
    
    db.save_job(job)
    return jsonify({'success': True, 'job': job.to_dict()})


@app.route('/api/linkedin/status')
def linkedin_status():
    """Check LinkedIn login status."""
    try:
        from jobhunt.scraper import LinkedInClient
        client = LinkedInClient()
        status = client.is_logged_in()
        client.close()
        return jsonify({'logged_in': status})
    except Exception as e:
        return jsonify({'logged_in': False, 'error': str(e)})


@app.route('/api/linkedin/login', methods=['POST'])
def linkedin_login():
    """Login to LinkedIn."""
    data = request.json
    email = data.get('email', '')
    password = data.get('password', '')
    
    if not email or not password:
        return jsonify({'success': False, 'error': 'Email and password required'}), 400
    
    try:
        from jobhunt.scraper import LinkedInClient
        client = LinkedInClient()
        success = client.login(email, password)
        client.close()
        
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Login failed. Check credentials.'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/linkedin/search', methods=['POST'])
def linkedin_search():
    """Search LinkedIn jobs with authentication."""
    data = request.json
    query = data.get('query', '')
    location = data.get('location', 'Remote')
    limit = data.get('limit', 15)
    
    if not query:
        return jsonify({'error': 'Query required'}), 400
    
    try:
        from jobhunt.scraper import LinkedInClient
        client = LinkedInClient()
        
        if not client.is_logged_in():
            client.close()
            return jsonify({'error': 'Not logged in to LinkedIn'}), 401
        
        jobs = client.search_jobs(query, location, limit)
        client.close()
        
        for job in jobs:
            db.save_job(job)
        
        return jsonify({
            'success': True,
            'jobs': [j.to_dict() for j in jobs]
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/jobs/search', methods=['POST'])
def search_jobs_api():
    """Search for jobs on LinkedIn/Indeed."""
    data = request.json
    query = data.get('query', '')
    location = data.get('location', 'Remote')
    limit = data.get('limit', 15)
    
    if not query:
        return jsonify({'error': 'Query required'}), 400
    
    try:
        from jobhunt.scraper import JobScraper
        scraper = JobScraper()
        
        jobs = scraper.search_jobs(query, location=location, limit=limit)
        scraper.close()
        
        for job in jobs:
            db.save_job(job)
        
        return jsonify({
            'success': True,
            'jobs': [j.to_dict() for j in jobs]
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/apply', methods=['POST'])
def apply_to_job():
    """Apply to a job by filling the application form."""
    data = request.json
    job_url = data.get('url', '')
    application_id = data.get('application_id')
    
    if not job_url:
        return jsonify({'error': 'URL required'}), 400
    
    resume = db.get_resume()
    if not resume:
        return jsonify({'error': 'No resume found. Please upload a resume first.'}), 400
    
    try:
        from jobhunt.form_filler import FormFiller
        from jobhunt.models import JobListing
        
        job = JobListing(
            id='',
            title='Job Application',
            company='',
            location='',
            url=job_url,
            source=None,
            description=''
        )
        
        result = {"success": False, "message": "", "fields_filled": 0}
        
        with FormFiller(headless=False) as filler:
            progress = []
            def callback(msg):
                progress.append(msg)
            
            fill_result = filler.fill_application(job_url, resume, job, callback)
            result["message"] = f"Filled {fill_result.get('filled', 0)} fields. Review the browser and submit manually."
            result["fields_filled"] = fill_result.get('filled', 0)
            result["success"] = fill_result.get('success', False)
            result["fields"] = fill_result.get('fields', {})
        
        return jsonify(result)
    
    except ImportError:
        return jsonify({
            'success': False,
            'error': 'Playwright not installed',
            'install': 'Run: pip install playwright && playwright install chromium'
        }), 500
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/applications')
def applications():
    apps = db.get_applications(limit=100)
    return render_template('applications.html', 
        applications=apps, 
        ApplicationStatus=ApplicationStatus
    )


@app.route('/application/<app_id>')
def application_detail(app_id):
    app = db.get_application(app_id)
    if not app:
        return redirect(url_for('applications'))
    
    interviews = db.get_interviews(application_id=app_id)
    emails = db.get_emails_for_application(app_id)
    return render_template('application_detail.html',
        application=app,
        interviews=interviews,
        emails=emails,
        InterviewType=InterviewType
    )


@app.route('/api/application/<app_id>', methods=['PUT'])
def update_application(app_id):
    app = db.get_application(app_id)
    if not app:
        return jsonify({'error': 'Not found'}), 404
    
    data = request.json
    if 'status' in data:
        app.status = ApplicationStatus(data['status'])
    if 'notes' in data:
        app.notes = data['notes']
    if 'contact_email' in data:
        app.contact_email = data['contact_email']
    if 'contact_name' in data:
        app.contact_name = data['contact_name']
    
    db.save_application(app)
    return jsonify({'success': True})


@app.route('/interviews')
def interviews():
    upcoming = db.get_upcoming_interviews(30)
    all_interviews = []
    for i in range(30):
        interviews = db.get_upcoming_interviews(i+1)
        for interview in interviews:
            if interview.status == InterviewStatus.COMPLETED:
                all_interviews.append(interview)
    
    return render_template('interviews.html',
        upcoming_interviews=upcoming,
        all_interviews=all_interviews[:20],
        InterviewType=InterviewType,
        InterviewStatus=InterviewStatus
    )


@app.route('/interview/<interview_id>')
def interview_detail(interview_id):
    interview = db.get_interview(interview_id)
    if not interview:
        return redirect(url_for('interviews'))
    
    app = db.get_application(interview.application_id) if interview.application_id else None
    resume = db.get_resume()
    
    prep_data = {}
    if app and resume:
        try:
            from jobhunt.interviews import InterviewPrep
            prep = InterviewPrep()
            job = db.get_job(app.job.id)
            if job:
                prep_data['questions'] = prep.generate_questions(job, resume, interview.interview_type)
                prep_data['questions_to_ask'] = prep.generate_questions_to_ask(job, interview.interview_type)
        except:
            pass
    
    return render_template('interview_detail.html',
        interview=interview,
        application=app,
        prep_data=prep_data,
        InterviewType=InterviewType,
        InterviewStatus=InterviewStatus
    )


@app.route('/api/interview/<interview_id>', methods=['PUT'])
def update_interview(interview_id):
    interview = db.get_interview(interview_id)
    if not interview:
        return jsonify({'error': 'Not found'}), 404
    
    data = request.json
    
    if 'status' in data:
        interview.status = InterviewStatus(data['status'])
    if 'notes' in data:
        interview.notes = data['notes']
    if 'feedback' in data:
        interview.feedback = data['feedback']
    if 'rating' in data:
        interview.rating = data['rating']
    if 'questions_asked' in data:
        interview.questions_asked = data['questions_asked']
    if 'follow_up_items' in data:
        interview.follow_up_items = data['follow_up_items']
    
    interview.updated_at = datetime.now()
    db.save_interview(interview)
    return jsonify({'success': True})


@app.route('/emails')
def emails():
    all_emails = db.get_emails(limit=100)
    return render_template('emails.html',
        emails=all_emails,
        EmailType=EmailType,
        EmailStatus=EmailStatus
    )


@app.route('/email/<email_id>')
def email_detail(email_id):
    email = db.get_email(email_id)
    if not email:
        return redirect(url_for('emails'))
    return render_template('email_detail.html', email=email)


@app.route('/api/email/generate', methods=['POST'])
def generate_email():
    data = request.json
    email_type = data.get('type')
    contact_id = data.get('contact_id')
    job_id = data.get('job_id')
    app_id = data.get('app_id')
    
    resume = db.get_resume()
    if not resume:
        return jsonify({'error': 'No resume found'}), 400
    
    contact = db.get_contact(contact_id) if contact_id else None
    job = db.get_job(job_id) if job_id else None
    
    try:
        from jobhunt.emailer import EmailComposer
        composer = EmailComposer()
        
        if email_type == 'cold':
            if not contact:
                return jsonify({'error': 'Contact required'}), 400
            email = composer.generate_cold_outreach(resume, contact, job)
        elif email_type == 'followup':
            original = db.get_email(data.get('original_id', ''))
            if not original:
                return jsonify({'error': 'Original email required'}), 400
            email = composer.generate_follow_up(resume, original)
        elif email_type == 'thankyou':
            if not app_id:
                return jsonify({'error': 'Application required'}), 400
            app = db.get_application(app_id)
            interviews = db.get_interviews(application_id=app_id)
            if not interviews:
                return jsonify({'error': 'No interviews found'}), 400
            interview = interviews[0]
            email = composer.generate_thank_you(
                resume,
                interview.interview_type.value,
                app.job.company if app else '',
                interview.interviewer_names,
                interview.questions_asked[:3] if interview.questions_asked else [],
                interview.answers_provided[:2] if interview.answers_provided else []
            )
            email.application_id = app_id
        else:
            return jsonify({'error': 'Invalid email type'}), 400
        
        db.save_email(email)
        return jsonify({'success': True, 'email': email.to_dict()})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/contacts')
def contacts():
    all_contacts = db.get_contacts()
    return render_template('contacts.html', contacts=all_contacts)


@app.route('/api/contact', methods=['POST'])
def create_contact():
    data = request.json
    import uuid
    
    from jobhunt.models import Contact
    contact = Contact(
        id=str(uuid.uuid4()),
        name=data.get('name', ''),
        email=data.get('email', ''),
        title=data.get('title', ''),
        company=data.get('company', ''),
        linkedin_url=data.get('linkedin_url', ''),
        notes=data.get('notes', ''),
        source=data.get('source', '')
    )
    
    db.save_contact(contact)
    return jsonify({'success': True, 'contact': contact.to_dict()})


@app.route('/resume')
def resume_page():
    resume = db.get_resume()
    return render_template('resume.html', resume=resume)


@app.route('/api/resume', methods=['POST', 'PUT'])
def save_resume_api():
    from jobhunt.models import Resume
    import json
    
    data = request.json
    resume = Resume(
        name=data.get('name', ''),
        email=data.get('email', ''),
        phone=data.get('phone', ''),
        location=data.get('location', ''),
        summary=data.get('summary', ''),
        linkedin_url=data.get('linkedin_url', ''),
        github_url=data.get('github_url', ''),
        experience=data.get('experience', []),
        education=data.get('education', []),
        skills=data.get('skills', []),
        projects=data.get('projects', []),
        certifications=data.get('certifications', []),
        languages=data.get('languages', [])
    )
    
    db.save_resume(resume)
    return jsonify({'success': True})


@app.route('/api/resume/parse', methods=['POST'])
def parse_resume():
    """Parse a PDF resume and extract structured data."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'Please upload a PDF file'}), 400
    
    try:
        from jobhunt.parser import ResumeParser
        
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name
        
        parser = ResumeParser()
        resume = parser.parse_file(tmp_path)
        
        os.unlink(tmp_path)
        
        if resume:
            return jsonify({
                'success': True,
                'resume': resume.to_dict(),
                'raw_text': parser.get_raw_text()[:1000]
            })
        else:
            return jsonify({'error': 'Could not parse resume'}), 400
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/resume/save-parsed', methods=['POST'])
def save_parsed_resume():
    """Save a parsed resume to the database."""
    from jobhunt.models import Resume
    
    data = request.json
    resume = Resume(
        name=data.get('name', ''),
        email=data.get('email', ''),
        phone=data.get('phone', ''),
        location=data.get('location', ''),
        summary=data.get('summary', ''),
        linkedin_url=data.get('linkedin_url', ''),
        github_url=data.get('github_url', ''),
        experience=data.get('experience', []),
        education=data.get('education', []),
        skills=data.get('skills', []),
        projects=data.get('projects', []),
        certifications=data.get('certifications', []),
        languages=data.get('languages', [])
    )
    
    db.save_resume(resume)
    return jsonify({'success': True})


@app.route('/calendar')
def calendar():
    events = db.get_upcoming_events(30)
    return render_template('calendar.html', events=events)


@app.route('/api/stats')
def stats_api():
    return jsonify(db.get_stats())


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'true').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)
