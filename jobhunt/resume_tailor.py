#!/usr/bin/env python3
"""
Resume tailor module - Tailors resumes for specific job applications using LLM.
"""

import json
import uuid
from pathlib import Path
from typing import Optional

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

from .models import JobListing, Resume


class ResumeTailor:
    def __init__(self, model: str = "llama3"):
        self.model = model
    
    def tailor_resume(
        self,
        resume: Resume,
        job: JobListing,
        emphasis: str = "Tailor the resume to match the job requirements"
    ) -> Resume:
        """Use LLM to tailor a resume for a specific job."""
        
        prompt = f"""You are a professional resume writer. Tailor the following resume for a job posting.

ORIGINAL RESUME:
{self._format_resume(resume)}

JOB POSTING:
Title: {job.title}
Company: {job.company}
Location: {job.location}
Description: {job.description[:2000]}

INSTRUCTIONS:
{emphasis}
- Highlight relevant skills and experiences
- Use keywords from the job description
- Keep the same structure (experience, education, skills, projects)
- Remove irrelevant details if needed
- Prioritize recent and relevant experience

Respond ONLY with a valid JSON object in this exact format:
{{
    "name": "Full Name",
    "email": "email@example.com", 
    "phone": "phone number",
    "location": "City, State",
    "summary": "Professional summary (2-3 sentences)",
    "experience": [
        {{
            "title": "Job Title",
            "company": "Company Name",
            "dates": "Start - End",
            "bullets": ["Accomplishment 1", "Accomplishment 2"]
        }}
    ],
    "education": [
        {{
            "degree": "Degree Name",
            "school": "School Name",
            "dates": "Graduation Year",
            "gpa": "GPA (optional)"
        }}
    ],
    "skills": ["skill1", "skill2", "skill3"],
    "projects": [
        {{
            "name": "Project Name",
            "description": "Brief description"
        }}
    ]
}}
"""
        
        if OLLAMA_AVAILABLE:
            try:
                response = ollama.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.3, "format": "json"}
                )
                
                content = response["message"]["content"]
                content = content.strip()
                
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                data = json.loads(content.strip())
                
                tailored = Resume(
                    name=data.get("name", resume.name),
                    email=data.get("email", resume.email),
                    phone=data.get("phone", resume.phone),
                    location=data.get("location", resume.location),
                    summary=data.get("summary", ""),
                    experience=data.get("experience", []),
                    education=data.get("education", []),
                    skills=data.get("skills", []),
                    projects=data.get("projects", [])
                )
                return tailored
                
            except Exception as e:
                print(f"LLM tailoring failed: {e}")
        
        return resume
    
    def generate_cover_letter(
        self,
        resume: Resume,
        job: JobListing
    ) -> str:
        """Generate a cover letter for a job application."""
        
        prompt = f"""Write a professional cover letter for the following job application.

CANDIDATE:
{self._format_resume(resume)}

JOB:
Title: {job.title}
Company: {job.company}
Location: {job.location}
Description: {job.description[:2000]}

Requirements mentioned:
{chr(10).join(f"- {r}" for r in job.requirements[:5])}

Write a concise, compelling cover letter (3-4 paragraphs) that:
- Expresses genuine interest in the role
- Highlights 2-3 most relevant qualifications
- Shows knowledge of the company
- Ends with a call to action

Keep it professional but personable. No placeholder text like [Company Name].
"""
        
        if OLLAMA_AVAILABLE:
            try:
                response = ollama.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.7}
                )
                return response["message"]["content"].strip()
            except Exception as e:
                print(f"Cover letter generation failed: {e}")
        
        return f"Dear Hiring Manager,\n\nI am writing to express my interest in the {job.title} position at {job.company}."
    
    def save_resume(
        self,
        resume: Resume,
        job: JobListing,
        output_dir="~/.maya/tailored_resumes",
        format="json"
    ) -> str:
        """Save a tailored resume to file."""
        output_dir = Path(output_dir).expanduser()
        output_dir.mkdir(parents=True, exist_ok=True)
        
        safe_company = "".join(c for c in job.company if c.isalnum() or c in " -").strip()
        safe_title = "".join(c for c in job.title if c.isalnum() or c in " -").strip()[:30]
        filename = f"{safe_company}_{safe_title}_{uuid.uuid4().hex[:6]}"
        
        filepath: Path
        if format == "json":
            filepath = output_dir / f"{filename}.json"
            with open(filepath, "w") as f:
                json.dump(resume.to_dict(), f, indent=2)
        elif format == "markdown":
            filepath = output_dir / f"{filename}.md"
            with open(filepath, "w") as f:
                f.write(self._resume_to_markdown(resume))
        elif format == "txt":
            filepath = output_dir / f"{filename}.txt"
            with open(filepath, "w") as f:
                f.write(self._resume_to_text(resume))
        else:
            filepath = output_dir / f"{filename}.json"
            with open(filepath, "w") as f:
                json.dump(resume.to_dict(), f, indent=2)
        
        return str(filepath)
    
    def save_cover_letter(
        self,
        content: str,
        job: JobListing,
        output_dir="~/.maya/tailored_resumes"
    ) -> str:
        """Save a cover letter to file."""
        output_dir = Path(output_dir).expanduser()
        output_dir.mkdir(parents=True, exist_ok=True)
        
        safe_company = "".join(c for c in job.company if c.isalnum() or c in " -").strip()
        safe_title = "".join(c for c in job.title if c.isalnum() or c in " -").strip()[:30]
        filename = f"{safe_company}_{safe_title}_cover_letter"
        
        filepath = output_dir / f"{filename}.txt"
        with open(filepath, "w") as f:
            f.write(content)
        
        return str(filepath)
    
    def _format_resume(self, resume: Resume) -> str:
        """Format resume for LLM prompt."""
        parts = [
            f"Name: {resume.name}",
            f"Email: {resume.email}",
            f"Phone: {resume.phone}",
            f"Location: {resume.location}",
            f"\nSummary: {resume.summary}" if resume.summary else "",
            "\nExperience:"
        ]
        
        for exp in resume.experience:
            parts.append(f"  - {exp.get('title', '')} at {exp.get('company', '')} ({exp.get('dates', '')})")
            for bullet in exp.get("bullets", []):
                parts.append(f"    * {bullet}")
        
        parts.append("\nEducation:")
        for edu in resume.education:
            parts.append(f"  - {edu.get('degree', '')} from {edu.get('school', '')} ({edu.get('dates', '')})")
        
        if resume.skills:
            parts.append(f"\nSkills: {', '.join(resume.skills)}")
        
        if resume.projects:
            parts.append("\nProjects:")
            for proj in resume.projects:
                parts.append(f"  - {proj.get('name', '')}: {proj.get('description', '')}")
        
        return "\n".join(parts)
    
    def _resume_to_markdown(self, resume: Resume) -> str:
        """Convert resume to markdown format."""
        md = [
            f"# {resume.name}",
            f"**Email:** {resume.email} | **Phone:** {resume.phone} | **Location:** {resume.location}",
            ""
        ]
        
        if resume.summary:
            md.append(f"## Summary\n{resume.summary}\n")
        
        if resume.experience:
            md.append("## Experience")
            for exp in resume.experience:
                md.append(f"### {exp.get('title', '')} | {exp.get('company', '')}")
                md.append(f"*{exp.get('dates', '')}*")
                for bullet in exp.get("bullets", []):
                    md.append(f"- {bullet}")
                md.append("")
        
        if resume.education:
            md.append("## Education")
            for edu in resume.education:
                md.append(f"- **{edu.get('degree', '')}**, {edu.get('school', '')} ({edu.get('dates', '')})")
            md.append("")
        
        if resume.skills:
            md.append(f"## Skills\n{', '.join(resume.skills)}\n")
        
        if resume.projects:
            md.append("## Projects")
            for proj in resume.projects:
                md.append(f"### {proj.get('name', '')}")
                md.append(f"{proj.get('description', '')}\n")
        
        return "\n".join(md)
    
    def _resume_to_text(self, resume: Resume) -> str:
        """Convert resume to plain text format."""
        return self._resume_to_markdown(resume)
