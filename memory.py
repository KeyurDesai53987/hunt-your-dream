#!/usr/bin/env python3
"""
Memory module - Handles user memory and profile.
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

MEMORY_FILE = Path(__import__("os").path.expanduser("~/Projects/MAYA/memory.json"))


class Memory:
    """User memory and profile manager."""
    
    def __init__(self, path: Path = MEMORY_FILE) -> None:
        self.path = path
        self.data: dict = self._load()
    
    def _load(self) -> dict:
        if self.path.exists():
            try:
                with open(self.path) as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {
            "profile": {
                "name": "",
                "age": "",
                "job": "",
                "location": "",
                "bio": "",
            },
            "interests": [],
            "mood_trends": [],
            "important_dates": {},
            "preferences": {},
            "topics": [],
            "last_topic": "",
            "bond_level": 0,
            "bond_history": [],
            "total_chats": 0,
            "conversations_count": 0,
            "negative_streak": 0,
            "last_interaction": "",
            "maya_mood": "happy",
            "mood_history": [],
            "energy": 100,
            "conversation_engagement": 0,
        }
    
    def save(self) -> None:
        with open(self.path, "w") as f:
            json.dump(self.data, f, indent=2)
    
    def extract_info(self, text: str) -> None:
        """Extract and save user information from conversation."""
        text_lower = text.lower()
        
        # Name patterns
        name_match = re.search(r"(?:my name is|i'm|i am|call me)\s+(\w+)", text_lower)
        if name_match and not self.data["profile"]["name"]:
            self.data["profile"]["name"] = name_match.group(1)
        
        # Age
        age_match = re.search(r"(?:i'?m|i am)\s+(\d{1,2})\s*(?:years?\s*old|yo)", text_lower)
        if age_match and not self.data["profile"]["age"]:
            self.data["profile"]["age"] = age_match.group(1)
        
        # Job
        job_match = re.search(r"(?:i work|i'?m working|i'?m a|job|profession).*?(?:as a|at|is)?\s+(?:a\s+)?(\w+)", text_lower)
        if job_match and not self.data["profile"]["job"]:
            job = job_match.group(1).strip()
            if len(job) > 2:
                self.data["profile"]["job"] = job
        
        # Location
        location_match = re.search(r"(?:i live|i'?m from|i'm in)\s+([a-zA-Z\s]+?)(?:\.|$|,)", text_lower)
        if location_match and not self.data["profile"]["location"]:
            self.data["profile"]["location"] = location_match.group(1).strip()
        
        # Interests - look for "i like", "i enjoy", "i love"
        interest_patterns = [
            r"i (?:like|enjoy|love|adore)\s+(.+?)(?:\.|$|,|\sand\s|\sbut\s)",
            r"my hobbies? (?:include|are)?\s+(.+?)(?:\.|$|,)",
            r"i'm (?:really |very )?into\s+(.+?)(?:\.|$|,)",
        ]
        
        for pattern in interest_patterns:
            matches = re.findall(pattern, text_lower)
            for match in matches:
                interest = match.strip().rstrip("s")
                if len(interest) > 2 and interest not in self.data["interests"]:
                    self.data["interests"].append(interest)
        
        # Track topics discussed
        topic_keywords = [
            "work", "job", "family", "friends", "health", "fitness",
            "music", "movies", "games", "travel", "food", "cooking",
            "sports", "reading", "coding", "programming", "school", "college",
        ]
        
        for topic in topic_keywords:
            if topic in text_lower and topic not in self.data["topics"]:
                self.data["topics"].append(topic)
        
        self.save()
    
    def update_mood(self, text: str) -> None:
        """Detect and track user mood."""
        text_lower = text.lower()
        
        # Positive moods
        positive = ["happy", "great", "good", "awesome", "amazing", "wonderful", "excited", "love", "loving", "fantastic"]
        # Negative moods
        negative = ["sad", "depressed", "lonely", "tired", "exhausted", "stressed", "anxious", "worried", "upset", "down", "bad"]
        
        mood = None
        for word in positive:
            if word in text_lower:
                mood = "positive"
                break
        for word in negative:
            if word in text_lower:
                mood = "negative"
                break
        
        if mood:
            self.data["mood_trends"].append({
                "mood": mood,
                "timestamp": datetime.now().isoformat(),
            })
            self.data["last_mood"] = mood
            
            # Keep only last 20 moods
            self.data["mood_trends"] = self.data["mood_trends"][-20:]
            self.save()
    
    def get_summary(self) -> str:
        """Get a summary of what we know about the user."""
        parts = []
        profile = self.data["profile"]
        
        if profile["name"]:
            parts.append(f"name: {profile['name']}")
        if profile["age"]:
            parts.append(f"age: {profile['age']}")
        if profile["job"]:
            parts.append(f"job: {profile['job']}")
        if profile["location"]:
            parts.append(f"location: {profile['location']}")
        
        if self.data["interests"]:
            parts.append(f"interests: {', '.join(self.data['interests'][-5:])}")
        
        if self.data["topics"]:
            parts.append(f"recent topics: {', '.join(self.data['topics'][-5:])}")
        
        if self.data.get("last_mood"):
            parts.append(f"current mood: {self.data['last_mood']}")
        
        return "; ".join(parts) if parts else "nothing yet"
    
    def get_last_topic(self) -> str:
        """Get the last discussed topic."""
        return self.data.get("last_topic", "")
    
    def set_last_topic(self, topic: str) -> None:
        self.data["last_topic"] = topic
        self.save()
    
    def get_bond_level(self) -> int:
        """Get current bond level (0-100)."""
        return self.data.get("bond_level", 0)
    
    def get_bond_tier(self) -> str:
        """Get bond tier name."""
        bond = self.get_bond_level()
        if bond < 20:
            return "Strangers"
        elif bond < 40:
            return "Acquaintances"
        elif bond < 60:
            return "Friends"
        elif bond < 80:
            return "Close Friends"
        else:
            return "Best Friends"
    
    def get_bond_description(self) -> str:
        """Get detailed bond info."""
        bond = self.get_bond_level()
        tier = self.get_bond_tier()
        
        desc = f"[Bond Level: {bond}/100 - {tier}]\n"
        
        if bond < 20:
            desc += "We just met. You're still a stranger to me."
        elif bond < 40:
            desc += "We're getting to know each other. Starting to warm up."
        elif bond < 60:
            desc += "We're friends now. I enjoy our chats!"
        elif bond < 80:
            desc += "We're close! I really care about you."
        else:
            desc += "You're like family to me. I'd do anything for you!"
        
        return desc
    
    def update_bond(self, delta: int) -> None:
        """Update bond level by delta amount."""
        current = self.get_bond_level()
        new_bond = max(0, min(100, current + delta))
        
        self.data["bond_level"] = new_bond
        self.data["bond_history"].append({
            "from": current,
            "to": new_bond,
            "delta": delta,
            "timestamp": datetime.now().isoformat(),
        })
        self.data["bond_history"] = self.data["bond_history"][-20:]
        
        self.save()
    
    def increment_chat(self) -> None:
        """Increment conversation counter."""
        self.data["total_chats"] = self.data.get("total_chats", 0) + 1
        self.save()
    
    def start_fresh(self) -> None:
        """Reset memory but keep bond level (for new relationship)."""
        self.data["profile"] = {
            "name": "",
            "age": "",
            "job": "",
            "location": "",
            "bio": "",
        }
        self.data["interests"] = []
        self.data["topics"] = []
        self.data["last_topic"] = ""
        self.save()
    
    def reset_bond(self) -> None:
        """Reset everything including bond (true stranger mode)."""
        self.data = {
            "profile": {
                "name": "",
                "age": "",
                "job": "",
                "location": "",
                "bio": "",
            },
            "interests": [],
            "mood_trends": [],
            "important_dates": {},
            "preferences": {},
            "topics": [],
            "last_topic": "",
            "bond_level": 0,
            "bond_history": [],
            "total_chats": 0,
            "conversations_count": 0,
            "negative_streak": 0,
            "last_interaction": "",
            "maya_mood": "happy",
            "mood_history": [],
            "energy": 100,
            "conversation_engagement": 0,
            "response_feedback": [],
            "last_maya_response": "",
            "preferences": {},
        }
        self.save()
    
    def get_negative_streak(self) -> int:
        """Get negative behavior streak count."""
        return self.data.get("negative_streak", 0)
    
    def increment_negative_streak(self) -> None:
        """Increment negative streak."""
        self.data["negative_streak"] = self.data.get("negative_streak", 0) + 1
        self.save()
    
    def reset_negative_streak(self) -> None:
        """Reset negative streak."""
        self.data["negative_streak"] = 0
        self.save()
    
    def get_maya_mood(self) -> str:
        """Get Maya's current mood."""
        return self.data.get("maya_mood", "happy")
    
    def set_maya_mood(self, mood: str) -> None:
        """Set Maya's mood and track history."""
        old_mood = self.data.get("maya_mood", "happy")
        self.data["maya_mood"] = mood
        self.data["mood_history"].append({
            "from": old_mood,
            "to": mood,
            "timestamp": datetime.now().isoformat(),
        })
        self.data["mood_history"] = self.data["mood_history"][-10:]
        self.save()
    
    def get_energy(self) -> int:
        """Get Maya's energy level (0-100)."""
        return self.data.get("energy", 100)
    
    def update_energy(self, delta: int) -> None:
        """Update Maya's energy."""
        self.data["energy"] = max(0, min(100, self.data.get("energy", 100) + delta))
        self.save()
    
    def get_engagement(self) -> int:
        """Get conversation engagement level."""
        return self.data.get("conversation_engagement", 0)
    
    def update_engagement(self, delta: int) -> None:
        """Update conversation engagement."""
        self.data["conversation_engagement"] = max(0, min(100, self.data.get("conversation_engagement", 0) + delta))
        self.save()
    
    def wants_to_talk(self) -> bool:
        """Determine if Maya wants to talk based on mood and energy."""
        mood = self.get_maya_mood()
        energy = self.get_energy()
        engagement = self.get_engagement()
        
        # Don't want to talk if:
        if mood == "angry" and energy < 30:
            return False
        if mood == "tired":
            return False
        if energy < 10:
            return False
        if mood == "annoyed" and engagement < 20:
            return False
        
        return True
    
    def should_end_conversation(self) -> bool:
        """Determine if Maya should end the conversation."""
        mood = self.get_maya_mood()
        energy = self.get_energy()
        
        # End if very tired, angry, or drained
        if mood == "angry" and energy < 20:
            return True
        if energy < 5:
            return True
        if mood == "tired" and energy < 15:
            return True
        
        return False
    
    def save_last_response(self, response: str) -> None:
        """Save Maya's last response for feedback tracking."""
        self.data["last_maya_response"] = response
        self.save()
    
    def add_feedback(self, is_positive: bool) -> None:
        """Add feedback on the last Maya response."""
        feedback_list = self.data.get("response_feedback", [])
        
        feedback_list.append({
            "positive": is_positive,
            "response": self.data.get("last_maya_response", ""),
            "timestamp": datetime.now().isoformat(),
        })
        
        # Keep last 50 feedbacks
        self.data["response_feedback"] = feedback_list[-50:]
        
        # Adjust bond based on feedback
        if is_positive:
            self.update_bond(1)
            self.update_energy(3)
        else:
            self.update_bond(-2)
            self.set_maya_mood("annoyed")
        
        self.save()
    
    def learn_preference(self, text: str) -> None:
        """Learn preference from natural language feedback."""
        text_lower = text.lower()
        prefs = self.data.get("preferences", {})
        
        # Response length preferences
        if "short" in text_lower or "brief" in text_lower or "concise" in text_lower:
            prefs["response_length"] = "short"
        elif "long" in text_lower or "detailed" in text_lower or "more" in text_lower:
            prefs["response_length"] = "long"
        
        # Tone preferences
        if "serious" in text_lower:
            prefs["tone"] = "serious"
        elif "funny" in text_lower or "humor" in text_lower:
            prefs["tone"] = "funny"
        elif "sweet" in text_lower or "caring" in text_lower:
            prefs["tone"] = "caring"
        elif "direct" in text_lower or "straight" in text_lower:
            prefs["tone"] = "direct"
        
        # Emotional preferences
        if "support" in text_lower or "help" in text_lower:
            prefs["supportiveness"] = "high"
        if "cheer" in text_lower or "upbeat" in text_lower:
            prefs["cheerfulness"] = "high"
        
        # Things to avoid
        if any(word in text_lower for word in ["don't", "avoid", "stop", "no more"]):
            if "emoji" in text_lower:
                prefs["avoid_emojis"] = True
            if "questions" in text_lower:
                prefs["avoid_questions"] = True
            if "advice" in text_lower or "lectur" in text_lower:
                prefs["avoid_advice"] = True
        
        self.data["preferences"] = prefs
        self.save()
    
    def get_preference_prompt(self) -> str:
        """Get learned preferences as a prompt addition."""
        prefs = self.data.get("preferences", {})
        
        if not prefs:
            return ""
        
        parts = []
        
        if prefs.get("response_length") == "short":
            parts.append("Keep responses VERY brief - 1 sentence max.")
        elif prefs.get("response_length") == "long":
            parts.append("You can give more detailed responses when appropriate.")
        
        if prefs.get("tone") == "serious":
            parts.append("Be more serious and matter-of-fact.")
        elif prefs.get("tone") == "funny":
            parts.append("Use humor when you can.")
        elif prefs.get("tone") == "caring":
            parts.append("Be extra warm and caring.")
        elif prefs.get("tone") == "direct":
            parts.append("Be direct and to the point.")
        
        if prefs.get("supportiveness") == "high":
            parts.append("Be extra supportive and helpful.")
        
        if prefs.get("cheerfulness") == "high":
            parts.append("Try to be more upbeat and cheerful.")
        
        if prefs.get("avoid_emojis"):
            parts.append("Don't use emojis.")
        
        if prefs.get("avoid_questions"):
            parts.append("Don't ask too many questions.")
        
        if prefs.get("avoid_advice"):
            parts.append("Don't give unsolicited advice - just listen.")
        
        return " | ".join(parts) if parts else ""
    
    def clear_preferences(self) -> None:
        """Clear all learned preferences."""
        self.data["preferences"] = {}
        self.data["response_feedback"] = []
        self.save()
