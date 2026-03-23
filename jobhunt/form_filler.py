#!/usr/bin/env python3
"""
Form filler module - Browser automation for filling job applications.
"""

import time
import re
from typing import Optional, Callable

from .models import Resume, JobListing


try:
    from playwright.sync_api import sync_playwright, Browser, Page, TimeoutError as PlaywrightTimeout
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False


class FormFiller:
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
    
    def __enter__(self):
        if PLAYWRIGHT_AVAILABLE:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(headless=self.headless)
            self.context = self.browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            self.page = self.context.new_page()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.browser:
            self.browser.close()
        if hasattr(self, "playwright"):
            self.playwright.stop()
    
    def fill_application(
        self,
        url: str,
        resume: Resume,
        job: JobListing,
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> dict:
        """Fill out a job application form."""
        if not PLAYWRIGHT_AVAILABLE:
            return {"success": False, "error": "Playwright not installed. Run: pip install playwright && playwright install chromium"}
        
        if not self.page:
            return {"success": False, "error": "Browser not initialized. Use 'with' statement."}
        
        try:
            progress_callback and progress_callback(f"Navigating to {url}...")
            self.page.goto(url, timeout=30000)
            time.sleep(2)
            
            progress_callback and progress_callback("Analyzing form fields...")
            
            result = self._auto_fill_form(resume, progress_callback)
            
            return result
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _auto_fill_form(
        self,
        resume: Resume,
        progress_callback: Optional[Callable] = None
    ) -> dict:
        """Automatically detect and fill form fields."""
        filled_count = 0
        skipped_count = 0
        field_map = self._detect_fields()
        
        for field_name, field_info in field_map.items():
            try:
                selector = field_info["selector"]
                field_type = field_info["type"]
                
                if field_type in ["text", "email", "tel", "number", "textarea"]:
                    value = self._get_value_for_field(field_name, resume)
                    if value:
                        self.page.fill(selector, value, timeout=5000)
                        filled_count += 1
                        progress_callback and progress_callback(f"Filled: {field_name}")
                    else:
                        skipped_count += 1
                elif field_type == "select":
                    value = self._get_value_for_select(field_name, resume)
                    if value:
                        self.page.select_option(selector, value, timeout=5000)
                        filled_count += 1
                elif field_type == "file":
                    if resume.name:
                        self._upload_resume(selector)
                        filled_count += 1
                        
            except Exception as e:
                skipped_count += 1
                continue
        
        return {
            "success": True,
            "filled": filled_count,
            "skipped": skipped_count,
            "fields": field_map
        }
    
    def _detect_fields(self) -> dict:
        """Detect form fields on the current page."""
        fields = {}
        
        inputs = self.page.query_selector_all("input")
        for inp in inputs:
            name = inp.get_attribute("name") or inp.get_attribute("id") or ""
            inp_type = inp.get_attribute("type") or "text"
            placeholder = inp.get_attribute("placeholder") or ""
            label = self._get_nearby_label(inp) or ""
            autocomplete = inp.get_attribute("autocomplete") or ""
            
            if inp_type in ["text", "email", "tel", "number", "hidden"]:
                fields[name or placeholder] = {
                    "selector": f'[name="{name}"]' if name else f'input[placeholder*="{placeholder}"]',
                    "type": inp_type,
                    "label": label
                }
        
        textareas = self.page.query_selector_all("textarea")
        for ta in textareas:
            name = ta.get_attribute("name") or ta.get_attribute("id") or ""
            placeholder = ta.get_attribute("placeholder") or ""
            label = self._get_nearby_label(ta) or ""
            
            fields[name or placeholder] = {
                "selector": f'[name="{name}"]' if name else "textarea",
                "type": "textarea",
                "label": label
            }
        
        selects = self.page.query_selector_all("select")
        for sel in selects:
            name = sel.get_attribute("name") or sel.get_attribute("id") or ""
            label = self._get_nearby_label(sel) or ""
            
            fields[name] = {
                "selector": f'[name="{name}"]',
                "type": "select",
                "label": label
            }
        
        file_inputs = self.page.query_selector_all('input[type="file"]')
        for fi in file_inputs:
            name = fi.get_attribute("name") or "resume"
            fields[name] = {
                "selector": f'[name="{name}"]',
                "type": "file",
                "label": "Resume upload"
            }
        
        return fields
    
    def _get_nearby_label(self, element) -> Optional[str]:
        """Get the label text near a form element."""
        try:
            label = self.page.query_selector(f'label[for="{element.get_attribute("id")}"]')
            if label:
                return label.text_content()
            
            parent = element.evaluate_handle("el => el.parentElement")
            if parent:
                label_text = parent.query_selector("label")
                if label_text:
                    return label_text.text_content()
        except:
            pass
        return None
    
    def _get_value_for_field(self, field_name: str, resume: Resume) -> Optional[str]:
        """Map form field to resume data."""
        field_lower = field_name.lower()
        
        if any(k in field_lower for k in ["first", "firstname", "fname"]):
            return resume.name.split()[0] if resume.name else ""
        if any(k in field_lower for k in ["last", "lastname", "lname", "surname"]):
            return " ".join(resume.name.split()[1:]) if len(resume.name.split()) > 1 else ""
        if any(k in field_lower for k in ["email", "e-mail"]):
            return resume.email
        if any(k in field_lower for k in ["phone", "tel", "mobile", "cell"]):
            return resume.phone
        if any(k in field_lower for k in ["location", "city", "address", "state"]):
            return resume.location
        if any(k in field_lower for k in ["linkedin", "url", "portfolio", "website"]):
            return resume.experience[0].get("linkedin", "") if resume.experience else ""
        
        return None
    
    def _get_value_for_select(self, field_name: str, resume: Resume) -> Optional[str]:
        """Map form field to select dropdown value."""
        field_lower = field_name.lower()
        
        if any(k in field_lower for k in ["state", "region"]):
            return self._match_state(resume.location)
        if any(k in field_lower for k in ["country"]):
            return "US"
        
        return None
    
    def _match_state(self, location: str) -> Optional[str]:
        """Match location to US state code."""
        states = {
            "california": "CA", "new york": "NY", "texas": "TX",
            "florida": "FL", "washington": "WA", "seattle": "WA",
            "massachusetts": "MA", "boston": "MA", "illinois": "IL",
            "chicago": "IL", "colorado": "CO", "denver": "CO",
            "georgia": "GA", "atlanta": "GA", "texas": "TX",
            "austin": "TX", "dallas": "TX", "remote": "Remote"
        }
        
        loc_lower = location.lower()
        for key, value in states.items():
            if key in loc_lower:
                return value
        return None
    
    def _upload_resume(self, selector: str, resume_path: str = "~/.maya/resume.pdf"):
        """Upload resume file."""
        import os
        path = os.path.expanduser(resume_path)
        if os.path.exists(path):
            self.page.set_input_files(selector, path)
    
    def submit_form(self) -> bool:
        """Submit the form by clicking submit button."""
        try:
            submit_selectors = [
                'button[type="submit"]',
                'input[type="submit"]',
                'button:has-text("Submit")',
                'button:has-text("Apply")',
                'a:has-text("Submit")',
                '[data-testid="submit"]'
            ]
            
            for selector in submit_selectors:
                try:
                    btn = self.page.query_selector(selector)
                    if btn and btn.is_visible():
                        btn.click(timeout=3000)
                        return True
                except:
                    continue
            
            self.page.keyboard.press("Control+Enter")
            return True
            
        except Exception:
            return False
    
    def take_screenshot(self, path: str = "form_screenshot.png"):
        """Take a screenshot of the current page."""
        if self.page:
            self.page.screenshot(path=path)
            return path
        return None
