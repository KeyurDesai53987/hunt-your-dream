#!/usr/bin/env python3
"""
Job scraper module - Scrapes job listings from various sources.
"""

import json
import os
import re
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from .models import JobListing, JobSource

CONFIG_PATH = Path(__file__).parent / "config.json"


def load_config() -> dict:
    """Load LinkedIn config."""
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text())
    return {}


def save_config(config: dict):
    """Save LinkedIn config."""
    CONFIG_PATH.write_text(json.dumps(config, indent=2))


class LinkedInClient:
    """LinkedIn authentication and job scraping."""
    
    def __init__(self):
        self.client = httpx.Client(timeout=30.0)
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        self.logged_in = False
        self._load_cookies()
    
    def _load_cookies(self):
        """Load cookies from config."""
        config = load_config()
        cookies_file = config.get("linkedin", {}).get("cookies_file")
        if cookies_file and Path(cookies_file).exists():
            import json
            try:
                cookies = json.loads(Path(cookies_file).read_text())
                for cookie in cookies:
                    self.client.cookies.set(cookie["name"], cookie["value"], domain=cookie.get("domain", ".linkedin.com"))
                self.logged_in = self._check_login()
            except:
                pass
    
    def _save_cookies(self):
        """Save cookies to config."""
        config = load_config()
        cookies = []
        for cookie in self.client.cookies:
            cookies.append({
                "name": cookie.name,
                "value": cookie.value,
                "domain": cookie.domain,
            })
        cookies_file = str(Path.home() / ".maya" / "linkedin_cookies.json")
        Path(cookies_file).parent.mkdir(parents=True, exist_ok=True)
        Path(cookies_file).write_text(json.dumps(cookies))
        
        if "linkedin" not in config:
            config["linkedin"] = {}
        config["linkedin"]["cookies_file"] = cookies_file
        save_config(config)
    
    def _check_login(self) -> bool:
        """Check if logged in."""
        try:
            resp = self.client.get("https://www.linkedin.com/feed/", headers=self.headers, follow_redirects=True)
            return "logout" in resp.text.lower() or "sign out" in resp.text.lower()
        except:
            return False
    
    def login(self, email: str, password: str) -> bool:
        """Login to LinkedIn."""
        config = load_config()
        if "linkedin" not in config:
            config["linkedin"] = {}
        config["linkedin"]["email"] = email
        save_config(config)
        
        try:
            session_resp = self.client.get("https://www.linkedin.com/login", headers=self.headers)
            soup = BeautifulSoup(session_resp.text, "html.parser")
            csrf = soup.find("input", {"name": "loginCsrfToken"})["value"]
            
            login_data = {
                "session_key": email,
                "session_password": password,
                "loginCsrfToken": csrf,
            }
            
            resp = self.client.post(
                "https://www.linkedin.com/checkpoint/lg/login-submit",
                data=login_data,
                headers=self.headers,
                follow_redirects=True
            )
            
            if self._check_login():
                self._save_cookies()
                self.logged_in = True
                return True
            
        except Exception as e:
            print(f"Login failed: {e}")
        
        return False
    
    def is_logged_in(self) -> bool:
        """Check login status."""
        return self.logged_in
    
    def search_jobs(self, query: str, location: str = "Remote", limit: int = 15) -> list[JobListing]:
        """Search LinkedIn jobs."""
        if not self.logged_in:
            return []
        
        jobs = []
        url = f"https://www.linkedin.com/jobs/search/?keywords={query.replace(' ', '%20')}&location={location.replace(' ', '%20')}&f_L=f&refresh"
        
        try:
            resp = self.client.get(url, headers=self.headers)
            soup = BeautifulSoup(resp.text, "html.parser")
            
            job_cards = soup.select(".job-card-container")
            
            for card in job_cards[:limit]:
                try:
                    title_elem = card.select_one(".job-card-list__title")
                    company_elem = card.select_one(".job-card-container__company-name")
                    location_elem = card.select_one(".job-card-container__metadata-item")
                    link_elem = card.select_one("a.job-card-list__title")
                    
                    if title_elem:
                        job_url = link_elem.get("href", "") if link_elem else ""
                        if job_url and not job_url.startswith("http"):
                            job_url = f"https://www.linkedin.com{job_url}"
                        
                        jobs.append(JobListing(
                            id=str(uuid.uuid4()),
                            title=title_elem.get_text(strip=True),
                            company=company_elem.get_text(strip=True) if company_elem else "",
                            location=location_elem.get_text(strip=True) if location_elem else location,
                            url=job_url,
                            source=JobSource.LINKEDIN
                        ))
                except:
                    continue
        
        except Exception as e:
            print(f"Search failed: {e}")
        
        return jobs
    
    def apply_url(self, job_url: str) -> Optional[str]:
        """Get the application URL for a job."""
        if not self.logged_in:
            return None
        
        try:
            resp = self.client.get(job_url, headers=self.headers)
            soup = BeautifulSoup(resp.text, "html.parser")
            
            apply_btn = soup.select_one(".jobs-apply-button")
            if apply_btn:
                return apply_btn.get("href")
            
            easy_apply = soup.select_one("[data-test-modal-id='job-application-easy-apply-modal']")
            if easy_apply:
                return job_url
        except:
            pass
        
        return job_url
    
    def close(self):
        """Close the client."""
        self.client.close()


class JobScraper:
    def __init__(self):
        self.client = httpx.Client(timeout=30.0)
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }
    
    def close(self):
        self.client.close()
    
    def scrape_url(self, url: str) -> Optional[JobListing]:
        """Scrape a job listing from a URL."""
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        
        if "linkedin.com" in domain:
            return self._scrape_linkedin(url)
        elif "indeed.com" in domain:
            return self._scrape_indeed(url)
        elif "glassdoor.com" in domain:
            return self._scrape_glassdoor(url)
        else:
            return self._scrape_generic(url)
    
    def search_jobs(self, query: str, source: JobSource = JobSource.LINKEDIN, 
                    location: str = "Remote", limit: int = 10) -> list[JobListing]:
        """Search for jobs on a job board."""
        if source == JobSource.LINKEDIN:
            return self._search_linkedin(query, location, limit)
        elif source == JobSource.INDEED:
            return self._search_indeed(query, location, limit)
        else:
            return []
    
    def _fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        try:
            response = self.client.get(url, headers=self.headers)
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None
    
    def _scrape_linkedin(self, url: str) -> Optional[JobListing]:
        soup = self._fetch_page(url)
        if not soup:
            return None
        
        title = ""
        company = ""
        location = ""
        description = ""
        
        title_elem = soup.select_one(".top-card-layout__title, h1.job-details-jobs-unified-top-card__job-title")
        if title_elem:
            title = title_elem.get_text(strip=True)
        
        company_elem = soup.select_one(".top-card-layout__second-pane-info .app-aware-link, .job-details-jobs-unified-top-card__company-name")
        if company_elem:
            company = company_elem.get_text(strip=True)
        
        location_elem = soup.select_one(".top-card-layout__first-pane-info .app-aware-link, .job-details-jobs-unified-top-card__bullet-item")
        if location_elem:
            location = location_elem.get_text(strip=True)
        
        desc_elem = soup.select_one(".jobs-description-content__text, .show-more-less-html__markup")
        if desc_elem:
            description = desc_elem.get_text(strip=True)
        
        if title:
            return JobListing(
                id=str(uuid.uuid4()),
                title=title,
                company=company,
                location=location,
                url=url,
                source=JobSource.LINKEDIN,
                description=description[:5000] if description else ""
            )
        return None
    
    def _scrape_indeed(self, url: str) -> Optional[JobListing]:
        soup = self._fetch_page(url)
        if not soup:
            return None
        
        title = ""
        company = ""
        location = ""
        description = ""
        
        title_elem = soup.select_one("h1.jobsearch-JobInfoTitle, h2[data-testid='jobTitle']")
        if title_elem:
            title = title_elem.get_text(strip=True)
        
        company_elem = soup.select_one("[data-testid='companyName'] .css-1atnn3a, .jobsearch-CompanyInfoWithoutHeaderImage a")
        if company_elem:
            company = company_elem.get_text(strip=True)
        
        location_elem = soup.select_one("[data-testid='jobLocation'] .css-1dk污染物6, #jobLocationText")
        if location_elem:
            location = location_elem.get_text(strip=True)
        
        desc_elem = soup.select_one("#jobDescriptionText, .jobsearch-JobComponent")
        if desc_elem:
            description = desc_elem.get_text(strip=True)
        
        if title:
            return JobListing(
                id=str(uuid.uuid4()),
                title=title,
                company=company,
                location=location,
                url=url,
                source=JobSource.INDEED,
                description=description[:5000] if description else ""
            )
        return None
    
    def _scrape_glassdoor(self, url: str) -> Optional[JobListing]:
        soup = self._fetch_page(url)
        if not soup:
            return None
        
        title_elem = soup.select_one(".JobDetail_jobTitle__nX9_R, h1")
        company_elem = soup.select_one(".EmployerProfile_employerName__W_fGc, .css-16uvmpc")
        location_elem = soup.select_one(".JobDetailLocation_jobLocation__McpqS, .css-1i55nw2")
        desc_elem = soup.select_one(".JobDetail_jobDescription__GAs0e, .desc")
        
        title = title_elem.get_text(strip=True) if title_elem else ""
        company = company_elem.get_text(strip=True) if company_elem else ""
        location = location_elem.get_text(strip=True) if location_elem else ""
        description = desc_elem.get_text(strip=True)[:5000] if desc_elem else ""
        
        if title:
            return JobListing(
                id=str(uuid.uuid4()),
                title=title,
                company=company,
                location=location,
                url=url,
                source=JobSource.GLASSDOOR,
                description=description
            )
        return None
    
    def _scrape_generic(self, url: str) -> Optional[JobListing]:
        soup = self._fetch_page(url)
        if not soup:
            return None
        
        title = ""
        company = ""
        description = ""
        
        title_elem = (
            soup.select_one("h1") or
            soup.select_one("[class*='title']") or
            soup.select_one("title")
        )
        if title_elem:
            title = title_elem.get_text(strip=True)[:200]
        
        company_elem = soup.select_one("[class*='company']")
        if company_elem:
            company = company_elem.get_text(strip=True)
        
        desc_elem = (
            soup.select_one("[class*='description']") or
            soup.select_one("article") or
            soup.select_one("main")
        )
        if desc_elem:
            description = desc_elem.get_text(strip=True)[:5000]
        
        if title:
            return JobListing(
                id=str(uuid.uuid4()),
                title=title,
                company=company or "Unknown Company",
                location="",
                url=url,
                source=JobSource.DIRECT,
                description=description
            )
        return None
    
    def _search_linkedin(self, query: str, location: str, limit: int) -> list[JobListing]:
        search_url = f"https://www.linkedin.com/jobs/search/?keywords={query}&location={location}"
        soup = self._fetch_page(search_url)
        
        if not soup:
            return []
        
        jobs = []
        job_cards = soup.select(".job-card-container, .occludable-update")
        
        for card in job_cards[:limit]:
            try:
                title_elem = card.select_one(".job-card-list__title, .job-card-container__link")
                company_elem = card.select_one(".job-card-container__company-name")
                location_elem = card.select_one(".job-card-container__metadata-item")
                link_elem = card.select_one("a")
                
                if title_elem:
                    link = str(link_elem.get("href")) if link_elem else ""
                    if link and not str(link).startswith("http"):
                        link = urljoin("https://www.linkedin.com", str(link))
                    
                    jobs.append(JobListing(
                        id=str(uuid.uuid4()),
                        title=title_elem.get_text(strip=True),
                        company=company_elem.get_text(strip=True) if company_elem else "",
                        location=location_elem.get_text(strip=True) if location_elem else location,
                        url=link,
                        source=JobSource.LINKEDIN
                    ))
            except Exception:
                continue
        
        return jobs
    
    def _search_indeed(self, query: str, location: str, limit: int) -> list[JobListing]:
        search_url = f"https://www.indeed.com/jobs?q={query}&l={location}"
        soup = self._fetch_page(search_url)
        
        if not soup:
            return []
        
        jobs = []
        job_cards = soup.select(".job_seen_behind_dataset, .mosaic-provider-jobcards")
        
        for card in job_cards[:limit]:
            try:
                title_elem = card.select_one("h2 a, .jobTitle a")
                company_elem = card.select_one(".companyName, .company_name")
                location_elem = card.select_one(".companyLocation, .location")
                link_elem = card.select_one("h2 a, .jobTitle a")
                
                if title_elem:
                    href = link_elem.get("href") if link_elem else None
                    link = str(href) if href else ""
                    if link and not link.startswith("http"):
                        link = urljoin("https://www.indeed.com", link)
                    
                    jobs.append(JobListing(
                        id=str(uuid.uuid4()),
                        title=title_elem.get_text(strip=True),
                        company=company_elem.get_text(strip=True) if company_elem else "",
                        location=location_elem.get_text(strip=True) if location_elem else location,
                        url=link,
                        source=JobSource.INDEED
                    ))
            except Exception:
                continue
        
        return jobs
