#!/usr/bin/env python3
"""
MAYA Tools - Agentic tools for the AI companion.

Provides tool-based functionality for time queries and reminders.
"""

from __future__ import annotations

import re
import subprocess
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional


class Tool(ABC):
    """Abstract base class for all tools."""
    
    name: str = ""
    patterns: list[re.Pattern] = []
    
    def match(self, user_input: str) -> bool:
        """Check if user input matches this tool's patterns."""
        return any(p.search(user_input.lower()) for p in self.patterns)
    
    @abstractmethod
    def run(self, user_input: str) -> str:
        """Execute the tool and return result."""
        pass


class TimeTool(Tool):
    """Tool for getting current time."""
    
    name = "time"
    patterns = [
        re.compile(r"what('?s|\s+is)?\s+(the\s+)?time"),
        re.compile(r"current\s+time"),
        re.compile(r"time\s+now"),
        re.compile(r"give\s+me\s+the\s+time"),
    ]
    
    def run(self, user_input: str) -> str:
        now = datetime.now()
        return f"It's {now.strftime('%I:%M %p')}"


class ReminderTool(Tool):
    """Tool for creating reminders in macOS Reminders app."""
    
    name = "reminder"
    patterns = [
        re.compile(r"remind me"),
        re.compile(r"set a reminder"),
        re.compile(r"\breminder\b"),
    ]
    
    def run(self, user_input: str) -> str:
        """Create a reminder based on user input."""
        try:
            reminder_text = self._extract_reminder_text(user_input)
            if not reminder_text:
                return "What would you like to be reminded about?"
            
            has_tomorrow = bool(re.search(r"\btomorrow\b", user_input.lower()))
            time_info = self._parse_time(user_input, has_tomorrow)
            
            if not time_info:
                if has_tomorrow:
                    date_str = self._get_default_tomorrow()
                else:
                    return "When should I remind you? (e.g., 'remind me to call mom at 3pm')"
            else:
                date_str = self._format_date(time_info, has_tomorrow)
            
            return self._create_reminder(reminder_text, date_str)
            
        except Exception as e:
            return f"Failed to create reminder: {e}"
    
    def _extract_reminder_text(self, user_input: str) -> Optional[str]:
        """Extract the reminder text from user input."""
        base_input = re.sub(r"\btomorrow\b", "", user_input.lower())
        
        time_pattern = r"(?:at|in|on)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)"
        time_match = re.search(time_pattern, base_input)
        
        if time_match:
            text = base_input[:time_match.start()].strip()
            text = re.sub(
                r"^(?:remind me to|remind me|set a reminder to|reminder to)\s+",
                "",
                text,
                flags=re.IGNORECASE,
            ).strip()
        else:
            match = re.search(
                r"(?:remind me to|remind me|set a reminder to|reminder to)\s+(.+)",
                base_input,
            )
            if match:
                text = match.group(1).strip()
            else:
                return None
        
        return text if text else None
    
    def _parse_time(self, user_input: str, has_tomorrow: bool) -> Optional[dict]:
        """Parse time from user input."""
        time_match = re.search(
            r"(?:at|in|on)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)",
            user_input.lower(),
        )
        
        if not time_match:
            return None
        
        time_str = time_match.group(1).strip()
        
        hour_match = re.match(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", time_str, re.IGNORECASE)
        if not hour_match:
            return None
        
        hour = int(hour_match.group(1))
        minute = int(hour_match.group(2)) if hour_match.group(2) else 0
        period = hour_match.group(3)
        
        if period:
            period = period.lower()
            if period == "pm" and hour != 12:
                hour += 12
            elif period == "am" and hour == 12:
                hour = 0
        
        if hour > 23:
            return None
        
        return {"hour": hour, "minute": minute}
    
    def _format_date(self, time_info: dict, has_tomorrow: bool) -> str:
        """Format date string for AppleScript."""
        now = datetime.now()
        day_offset = 1 if has_tomorrow else 0
        
        dt = now.replace(
            hour=time_info["hour"],
            minute=time_info["minute"],
            second=0,
            microsecond=0,
        )
        dt = dt.replace(day=now.day + day_offset)
        
        return dt.strftime("%m/%d/%Y %I:%M %p")
    
    def _get_default_tomorrow(self) -> str:
        """Get default time (9 AM) for tomorrow."""
        now = datetime.now()
        dt = now.replace(hour=9, minute=0, second=0, microsecond=0)
        dt = dt.replace(day=now.day + 1)
        return dt.strftime("%m/%d/%Y %I:%M %p")
    
    def _create_reminder(self, text: str, date_str: str) -> str:
        """Create reminder in macOS Reminders app."""
        script = (
            f'tell application "Reminders" to make new reminder '
            f'with properties {{name:"MAYA: {text}", due date:date "{date_str}"}}'
        )
        
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
        )
        
        if result.returncode != 0:
            raise RuntimeError(result.stderr)
        
        return f"Reminder set for {date_str}: '{text}'"


class MayaTools:
    """Manager for all available tools."""
    
    def __init__(self, history: Optional[object] = None) -> None:
        self.tools: list[Tool] = [
            TimeTool(),
            ReminderTool(),
            JobHuntTool(),
        ]
    
    def check(self, user_input: str) -> Optional[Tool]:
        """Check if user input matches any tool and return it."""
        for tool in self.tools:
            if tool.match(user_input):
                return tool
        return None


class JobHuntTool(Tool):
    """Tool for job hunting assistance."""
    
    name = "jobhunt"
    patterns = [
        re.compile(r"\bjob\b"),
        re.compile(r"\bhunt(?:ing)?\b"),
        re.compile(r"\bresume\b"),
        re.compile(r"\bapply\b"),
        re.compile(r"\bapplication\b"),
        re.compile(r"\bjob\s*search\b"),
        re.compile(r"\bfind\s*me\s*a\s*job\b"),
        re.compile(r"\blook(?:ing)?\s*for\s*work\b"),
        re.compile(r"\binterview\b"),
        re.compile(r"\bcold\s*email\b"),
        re.compile(r"\bfollow[-\s]*up\b"),
        re.compile(r"\boutreach\b"),
        re.compile(r"\bcover\s*letter\b"),
        re.compile(r"\bcontact\b"),
    ]
    
    def run(self, user_input: str) -> str:
        """Provide job hunting assistance info."""
        help_text = """
I can help you with job hunting! Here's what I can do:

**Job Search**
  jobhunt search "software engineer" --location "Remote"
  jobhunt scrape "https://..."

**Resume & Applications**
  jobhunt resume --file resume.json
  jobhunt tailor <job_id> --show
  jobhunt apply <job_id>
  jobhunt status -v

**Interviews**
  jobhunt interview schedule <app_id> --type technical
  jobhunt interview prep <interview_id>
  jobhunt interview complete <interview_id>
  jobhunt interview upcoming

**Email Outreach**
  jobhunt contact add
  jobhunt email cold <contact_id> --job-id <job_id>
  jobhunt email followup <email_id>
  jobhunt email thankyou <app_id>
  jobhunt email list

**Calendar**
  jobhunt calendar --days 7

Run `python -m jobhunt.cli --help` for all commands.
"""
        return help_text.strip()
