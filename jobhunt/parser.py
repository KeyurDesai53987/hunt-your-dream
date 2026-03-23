#!/usr/bin/env python3
"""
Resume Parser - Extract structured data from PDF resumes using LLM.
Combines OCR for scanned PDFs with AI-powered extraction.
"""

import json
import re
from pathlib import Path
from typing import Optional, List, Dict

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

try:
    from PyPDF2 import PdfReader
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

from .models import Resume


class ResumeParser:
    def __init__(self, model: str = "llama3"):
        self.model = model
        self.text = ""
        self.lines = []
        self.used_ocr = False
    
    def parse_file(self, filepath: str) -> Optional[Resume]:
        """Parse a PDF resume file and extract structured data."""
        filepath = Path(filepath).expanduser()
        
        if not filepath.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
        
        self.text = self._extract_text(str(filepath))
        self.lines = [l.strip() for l in self.text.split('\n') if l.strip()]
        
        if not self.text or len(self.text.strip()) < 50:
            self.text = self._extract_with_ocr(str(filepath))
            self.lines = [l.strip() for l in self.text.split('\n') if l.strip()]
        
        if not self.text:
            return None
        
        return self._parse_with_llm()
    
    def parse_text(self, text: str) -> Resume:
        """Parse resume data from raw text."""
        self.text = text
        self.lines = [l.strip() for l in text.split('\n') if l.strip()]
        return self._parse_with_llm()
    
    def _extract_text(self, filepath: str) -> str:
        """Extract text from PDF file."""
        text = ""
        
        if PDFPLUMBER_AVAILABLE:
            try:
                with pdfplumber.open(filepath) as pdf:
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                if len(text.strip()) > 50:
                    return text.strip()
            except Exception as e:
                print(f"pdfplumber failed: {e}")
        
        if PYPDF2_AVAILABLE:
            try:
                reader = PdfReader(filepath)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                if len(text.strip()) > 50:
                    return text.strip()
            except Exception as e:
                print(f"PyPDF2 failed: {e}")
        
        return text
    
    def _extract_with_ocr(self, filepath: str) -> str:
        """Extract text using OCR (for scanned/image PDFs)."""
        if not OCR_AVAILABLE:
            return ""
        
        try:
            from pdf2image import convert_from_path
            
            images = convert_from_path(filepath, dpi=200)
            text = ""
            
            for image in images:
                page_text = pytesseract.image_to_string(image, config='--psm 6')
                text += page_text + "\n"
            
            self.used_ocr = True
            return text.strip()
            
        except Exception as e:
            print(f"OCR failed: {e}")
        
        return ""
    
    def _parse_with_llm(self) -> Optional[Resume]:
        """Use LLM to parse resume text into structured data."""
        if not OLLAMA_AVAILABLE:
            return self._parse_fallback()
        
        prompt = f"""You are a resume parser. Extract structured information from this resume text.

Return ONLY valid JSON in this exact format:
{{
    "name": "Full Name",
    "email": "email@example.com",
    "phone": "phone number",
    "location": "City, State or Country",
    "linkedin_url": "https://linkedin.com/in/...",
    "github_url": "https://github.com/...",
    "summary": "2-3 sentence professional summary",
    "experience": [
        {{
            "title": "Job Title",
            "company": "Company Name",
            "dates": "Jan 2020 - Present",
            "bullets": ["Key accomplishment 1", "Key accomplishment 2"]
        }}
    ],
    "education": [
        {{
            "degree": "Bachelor of Science in Computer Science",
            "school": "University Name",
            "dates": "2018 - 2022",
            "gpa": "3.8"
        }}
    ],
    "skills": ["Python", "JavaScript", "React", "SQL"],
    "projects": [
        {{
            "name": "Project Name",
            "description": "Brief description of the project"
        }}
    ]
}}

RESUME TEXT:
{self.text[:8000]}

Return ONLY the JSON, no other text. If a field is not found, use empty string or empty array.
"""
        
        try:
            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                options={"temperature": 0.1, "format": "json"}
            )
            
            content = response["message"]["content"].strip()
            
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            
            data = json.loads(content.strip())
            
            return Resume(
                name=data.get("name", ""),
                email=data.get("email", ""),
                phone=data.get("phone", ""),
                location=data.get("location", ""),
                linkedin_url=data.get("linkedin_url", ""),
                github_url=data.get("github_url", ""),
                summary=data.get("summary", ""),
                experience=data.get("experience", []),
                education=data.get("education", []),
                skills=data.get("skills", []),
                projects=data.get("projects", []),
            )
            
        except Exception as e:
            print(f"LLM parsing failed: {e}")
            return self._parse_fallback()
    
    def _parse_fallback(self) -> Resume:
        """Fallback parsing using regex (for when LLM is not available)."""
        return Resume(
            name=self._extract_name(),
            email=self._extract_email(),
            phone=self._extract_phone(),
            location=self._extract_location(),
            linkedin_url=self._extract_linkedin(),
            github_url=self._extract_github(),
            summary=self._extract_summary(),
            experience=self._extract_experience(),
            education=self._extract_education(),
            skills=self._extract_skills(),
            projects=self._extract_projects(),
        )
    
    def _extract_name(self) -> str:
        """Extract candidate name."""
        for line in self.lines[:15]:
            line = line.strip()
            cleaned = re.sub(r'[^\w\s\.\-\']', '', line)
            if len(cleaned) > 2 and len(cleaned) < 60:
                if not re.search(r'@|\.com|linkedin|github|http', line.lower()):
                    if not re.match(r'^[0-9\-\+\(\)\s\#\*]+$', line):
                        return cleaned.title()
        return ""
    
    def _extract_email(self) -> str:
        """Extract email address."""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        match = re.search(email_pattern, self.text, re.IGNORECASE)
        return match.group(0).lower() if match else ""
    
    def _extract_phone(self) -> str:
        """Extract phone number."""
        patterns = [
            r'\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}',
            r'\+[0-9]{1,3}[-.\s]?[0-9]{2,4}[-.\s]?[0-9]{2,4}[-.\s]?[0-9]{2,4}',
        ]
        for pattern in patterns:
            match = re.search(pattern, self.text)
            if match:
                return re.sub(r'[^\d+\-()\s]', '', match.group())
        return ""
    
    def _extract_location(self) -> str:
        """Extract location."""
        patterns = [
            r'([A-Z][a-zA-Z\s]+),\s*([A-Z]{2})(?:\s*\d{5})?',
            r'(?:Location|from)[\s:]*([A-Z][a-zA-Z\s,]+(?:Remote|Hybrid))',
        ]
        for pattern in patterns:
            match = re.search(pattern, self.text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return ""
    
    def _extract_linkedin(self) -> str:
        """Extract LinkedIn URL."""
        patterns = [
            r'linkedin\.com/in/[A-Za-z0-9_-]+',
            r'linkedin\.com/pub/[A-Za-z0-9_-]+',
        ]
        for pattern in patterns:
            match = re.search(pattern, self.text, re.IGNORECASE)
            if match:
                return f"https://{match.group(0)}"
        return ""
    
    def _extract_github(self) -> str:
        """Extract GitHub URL."""
        patterns = [
            r'github\.com/[A-Za-z0-9_-]+',
            r'https?://(?:www\.)?github\.com/[A-Za-z0-9_-]+',
        ]
        for pattern in patterns:
            match = re.search(pattern, self.text, re.IGNORECASE)
            if match:
                url = match.group(0)
                if not url.startswith('http'):
                    return f"https://{url}"
                return url
        return ""
    
    def _extract_summary(self) -> str:
        """Extract summary."""
        keywords = ['summary', 'profile', 'objective', 'about']
        for i, line in enumerate(self.lines[:30]):
            if any(kw in line.lower().strip() for kw in keywords):
                summary_lines = []
                for j in range(i+1, min(i+6, len(self.lines))):
                    next_line = self.lines[j].strip()
                    if any(kw in next_line.lower() for kw in ['experience', 'education', 'skills', 'work']):
                        break
                    if len(next_line) > 10:
                        summary_lines.append(next_line)
                if summary_lines:
                    return ' '.join(summary_lines)[:500]
        return ""
    
    def _extract_skills(self) -> List[str]:
        """Extract skills."""
        skill_keywords = {
            'python', 'java', 'javascript', 'typescript', 'react', 'reactjs', 'angular', 'vue', 'vuejs',
            'node', 'nodejs', 'express', 'django', 'flask', 'fastapi', 'spring', 'rails',
            'sql', 'mysql', 'postgresql', 'postgres', 'mongodb', 'redis', 'elasticsearch', 'sqlite',
            'aws', 'azure', 'gcp', 'google cloud', 'docker', 'kubernetes', 'k8s', 'terraform',
            'git', 'github', 'gitlab', 'bitbucket', 'jenkins', 'ci/cd', 'circleci', 'github actions',
            'html', 'css', 'sass', 'less', 'bootstrap', 'tailwind', 'rest api', 'graphql',
            'machine learning', 'deep learning', 'tensorflow', 'pytorch', 'keras', 'nlp',
            'pandas', 'numpy', 'scikit-learn', 'data analysis', 'data science', 'analytics',
            'agile', 'scrum', 'jira', 'linux', 'unix', 'bash', 'shell', 'powershell',
            'c++', 'c#', 'go', 'golang', 'rust', 'ruby', 'php', 'swift', 'kotlin',
            'typescript', 'graphql', 'apollo', 'redux', 'nextjs', 'nuxt', 'svelte',
            'firebase', 'supabase', 'heroku', 'vercel', 'netlify', 'aws lambda',
            'communication', 'leadership', 'teamwork', 'problem solving', 'analytical',
            'project management', 'product management', 'design', 'figma', 'sketch',
            'testing', 'jest', 'mocha', 'cypress', 'selenium', 'unittest',
            'security', 'oauth', 'jwt', 'ssl', 'encryption',
            'microservices', 'monolith', 'architecture', 'system design',
        }
        
        text_lower = self.text.lower()
        found_skills = set()
        
        for skill in skill_keywords:
            if skill in text_lower:
                found_skills.add(skill.title() if len(skill) > 3 else skill.upper())
        
        return sorted(list(found_skills))[:30]
    
    def _extract_experience(self) -> List[Dict]:
        """Extract experience entries."""
        experience = []
        
        section_keywords = ['experience', 'work history', 'employment', 'professional experience']
        start_idx = None
        
        for i, line in enumerate(self.lines):
            if any(kw in line.lower() for kw in section_keywords) and len(line) < 50:
                start_idx = i
                break
        
        if start_idx is None:
            return []
        
        end_idx = len(self.lines)
        for i in range(start_idx + 1, len(self.lines)):
            line_lower = self.lines[i].lower()
            if any(kw in line_lower for kw in ['education', 'skills', 'projects', 'certifications']) and len(self.lines[i]) < 40:
                end_idx = i
                break
        
        exp_section = self.lines[start_idx:end_idx]
        
        current_exp = {}
        bullet_points = []
        
        for line in exp_section:
            line = line.strip()
            if not line:
                continue
            
            date_pattern = r'(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*\d{4}|(?:19|20)\d{2})\s*[-–—to]+\s*(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*\d{4}|(?:present|current|now)|(?:19|20)\d{2})?'
            if re.search(date_pattern, line, re.IGNORECASE):
                if current_exp and bullet_points:
                    current_exp['bullets'] = bullet_points[:5]
                    experience.append(current_exp)
                    current_exp = {}
                    bullet_points = []
                current_exp['dates'] = line.strip()
                continue
            
            if re.match(r'^[\u2022\u2023\u25E6\u2043\u2219•\-\*]\s*', line) or re.match(r'^\d+\.\s*', line):
                bullet = re.sub(r'^[\u2022\u2023\u25E6\u2043\u2219•\-\*]\s*', '', line).strip()
                bullet = re.sub(r'^\d+\.\s*', '', bullet).strip()
                if len(bullet) > 10 and len(bullet) < 300:
                    bullet_points.append(bullet)
                continue
            
            title_keywords = ['engineer', 'developer', 'manager', 'analyst', 'designer', 'architect', 'lead', 'senior', 'junior', 'intern', 'associate', 'director', 'chief', 'head', 'specialist', 'coordinator']
            if any(kw in line.lower() for kw in title_keywords) and len(line) < 80 and not line.endswith((')', ',')):
                if current_exp and bullet_points:
                    current_exp['bullets'] = bullet_points[:5]
                    experience.append(current_exp)
                    current_exp = {}
                    bullet_points = []
                current_exp['title'] = line.strip()
                continue
            
            company_indicators = ['inc', 'llc', 'corp', 'ltd', 'co.', 'company', 'group', 'labs', 'technologies', 'solutions', 'services']
            if any(kw in line.lower() for kw in company_indicators) and len(line) < 80:
                current_exp['company'] = line.strip()
                continue
        
        if current_exp and bullet_points:
            current_exp['bullets'] = bullet_points[:5]
            experience.append(current_exp)
        
        return experience[:8]
    
    def _extract_education(self) -> List[Dict]:
        """Extract education entries."""
        education = []
        
        section_keywords = ['education', 'academic', 'qualification', 'degree']
        start_idx = None
        
        for i, line in enumerate(self.lines):
            if any(kw in line.lower() for kw in section_keywords) and len(line) < 50:
                start_idx = i
                break
        
        if start_idx is None:
            return []
        
        end_idx = len(self.lines)
        for i in range(start_idx + 1, len(self.lines)):
            line_lower = self.lines[i].lower()
            if any(kw in line_lower for kw in ['experience', 'skills', 'projects', 'certifications']) and len(self.lines[i]) < 40:
                end_idx = i
                break
        
        edu_section = self.lines[start_idx:end_idx]
        
        current_edu = {}
        
        for line in edu_section:
            line = line.strip()
            if not line:
                continue
            
            degree_keywords = ['bachelor', 'master', 'phd', 'doctorate', 'associate', 'diploma', 'certificate']
            if any(kw in line.lower() for kw in degree_keywords) and len(line) < 100:
                current_edu['degree'] = line.strip()
                continue
            
            date_pattern = r'(?:(?:19|20)\d{2})\s*[-–—to]+\s*(?:(?:19|20)\d{2}|present|current)?'
            if re.search(date_pattern, line) and len(line) < 30:
                current_edu['dates'] = line.strip()
                continue
            
            school_indicators = ['university', 'college', 'institute', 'school', 'academy']
            if any(kw in line.lower() for kw in school_indicators) and len(line) < 80:
                current_edu['school'] = line.strip()
                continue
            
            gpa_pattern = r'gpa[:\s]*\d+\.\d+'
            if re.search(gpa_pattern, line, re.IGNORECASE):
                match = re.search(gpa_pattern, line, re.IGNORECASE)
                current_edu['gpa'] = match.group(0).split(':')[-1].strip()
                continue
        
        if current_edu:
            education.append(current_edu)
        
        return education[:5]
    
    def _extract_projects(self) -> List[Dict]:
        """Extract projects."""
        projects = []
        
        section_keywords = ['projects', 'personal projects', 'key projects']
        start_idx = None
        
        for i, line in enumerate(self.lines):
            if any(kw in line.lower() for kw in section_keywords) and len(line) < 40:
                start_idx = i
                break
        
        if start_idx is None:
            return []
        
        end_idx = len(self.lines)
        for i in range(start_idx + 1, len(self.lines)):
            line_lower = self.lines[i].lower()
            if any(kw in line_lower for kw in ['experience', 'education', 'skills']) and len(self.lines[i]) < 40:
                end_idx = i
                break
        
        proj_section = self.lines[start_idx:end_idx]
        
        for line in proj_section:
            line = line.strip()
            if not line:
                continue
            
            if re.match(r'^[\u2022\u2023\u25E6\u2043\u2219•\-\*]\s*', line) or re.match(r'^\d+\.\s*', line):
                project_name = re.sub(r'^[\u2022\u2023\u25E6\u2043\u2219•\-\*]\s*', '', line).strip()
                project_name = re.sub(r'^\d+\.\s*', '', project_name).strip()
                if len(project_name) > 3 and len(project_name) < 80:
                    projects.append({'name': project_name, 'description': ''})
        
        return projects[:5]
    
    def get_raw_text(self) -> str:
        """Return the raw extracted text."""
        return self.text
