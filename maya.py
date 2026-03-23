#!/usr/bin/env python3
"""
MAYA - Core classes for the AI Companion.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from tools import MayaTools
    from llm import LLM
    from memory import Memory

# Configuration
LOG_DIR = Path(__import__("os").path.expanduser("~/Projects/MAYA/logs"))
CONFIG_FILE = Path(__import__("os").path.expanduser("~/Projects/MAYA/config.json"))
HISTORY_FILE = Path(__import__("os").path.expanduser("~/Projects/MAYA/history.json"))

LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / f"maya_{datetime.now().strftime('%Y%m%d')}.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("MAYA")


def get_best_model() -> str:
    """Auto-select best available Ollama model, downloading llama3 if needed."""
    import urllib.request
    
    preferred = ["llama3", "mistral", "mixtral", "gemma"]
    
    try:
        req = urllib.request.Request("http://localhost:11434/api/tags")
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read())
            available = [m["name"] for m in data.get("models", [])]
        
        has_llama3 = any("llama3" in m.lower() for m in available)
        
        if not has_llama3:
            print("Downloading llama3...")
            import subprocess
            subprocess.run(["ollama", "pull", "llama3"], capture_output=True)
            
            with urllib.request.urlopen(req) as response:
                data = json.loads(response.read())
                available = [m["name"] for m in data.get("models", [])]
        
        for p in preferred:
            for a in available:
                if p in a.lower():
                    return a
        
        return available[0] if available else "gemma3:4b"
    except Exception as e:
        logger.warning(f"Could not get model list: {e}")
        return "gemma3:4b"


class Config:
    """Configuration manager for MAYA settings."""
    
    DEFAULT = {
        "model": "auto",
        "temperature": 0.8,
        "max_tokens": 200,
        "system_prompt": "You're Maya. Keep responses SHORT - 1-3 sentences. Be casual.",
        "llm_tools": False,
    }
    
    def __init__(self) -> None:
        self.data: dict = self._load()
    
    def _load(self) -> dict:
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE) as f:
                    return {**self.DEFAULT, **json.load(f)}
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Could not load config: {e}")
        return self.DEFAULT.copy()


class History:
    """Chat history manager with persistent storage."""
    
    def __init__(self, path: Path = HISTORY_FILE) -> None:
        self.path = path
        self.data: dict = self._load()
    
    def _load(self) -> dict:
        if self.path.exists():
            try:
                with open(self.path) as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Could not load history: {e}")
        return {"messages": [], "last_chat": None, "user_info": {}}
    
    def save(self) -> None:
        try:
            with open(self.path, "w") as f:
                json.dump(self.data, f, indent=2)
        except IOError as e:
            logger.error(f"Could not save history: {e}")
    
    def add_message(self, role: str, content: str) -> None:
        self.data.setdefault("messages", []).append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })
        self.data["last_chat"] = datetime.now().isoformat()
        self.save()
    
    def get_messages(self, limit: int = 10) -> list[dict]:
        return self.data.get("messages", [])[-limit:]
    
    def last_chat_time(self) -> Optional[datetime]:
        if t := self.data.get("last_chat"):
            return datetime.fromisoformat(t)
        return None
    
    def get_info(self, key: str) -> Optional[str]:
        return self.data.get("user_info", {}).get(key)
    
    def save_info(self, key: str, value: str) -> None:
        self.data.setdefault("user_info", {})[key] = value
        self.save()
    
    def clear(self) -> None:
        self.data = {"messages": [], "last_chat": None, "user_info": {}}
        self.save()


class Maya:
    """Main AI Companion class."""
    
    def __init__(
        self,
        config: Config,
        history: History,
        tools: "MayaTools",
        llm: "LLM",
        memory: "Memory",
    ) -> None:
        self.config = config
        self.history = history
        self.tools = tools
        self.llm = llm
        self.memory = memory
        self.system_prompt = config.data.get("system_prompt", "")
        self.llm_tools_enabled = config.data.get("llm_tools", False)
        self.messages: list[dict] = self._build_messages()
        logger.info(f"Maya ready: {llm.model}")
    
    def _get_personality_prompt(self) -> str:
        """Get personality prompt based on bond level."""
        bond = self.memory.get_bond_level()
        
        personalities = self.config.data.get("personalities", {})
        
        if bond < 20:
            return personalities.get("0", "")
        elif bond < 40:
            return personalities.get("20", "")
        elif bond < 60:
            return personalities.get("40", "")
        elif bond < 80:
            return personalities.get("60", "")
        elif bond < 100:
            return personalities.get("80", "")
        else:
            return personalities.get("100", "")
    
    def _build_messages(self) -> list[dict]:
        """Build message list with current time, memory context, bond-based personality."""
        now = datetime.now()
        time_str = now.strftime("%A, %B %d, %Y at %I:%M %p")
        
        # Get bond-based personality
        personality = self._get_personality_prompt()
        
        # Build system prompt with context
        system_parts = [
            self.system_prompt,
            f"[Current time: {time_str}]",
            f"[Your personality with this person: {personality}]",
        ]
        
        # Add user memory context based on bond
        bond = self.memory.get_bond_level()
        
        # Learned preferences from feedback
        preference_prompt = self.memory.get_preference_prompt()
        if preference_prompt:
            system_parts.append(f"[User preferences: {preference_prompt}]")
        
        # Strangers (bond < 20): minimal memory
        if bond >= 20:
            profile = self.memory.data.get("profile", {})
            if profile.get("name"):
                system_parts.append(f"[Their name: {profile['name']}]")
        
        if bond >= 40:
            memory_summary = self.memory.get_summary()
            if memory_summary != "nothing yet":
                system_parts.append(f"[You know about them: {memory_summary}]")
        
        if bond >= 60:
            if self.memory.data.get("interests"):
                interests = ", ".join(self.memory.data["interests"])
                system_parts.append(f"[Their interests: {interests}]")
        
        # Recent conversation context
        recent_messages = self.history.get_messages(limit=6)
        if bond >= 40 and recent_messages:
            topic = self.memory.get_last_topic()
            if topic:
                system_parts.append(f"[Last topic: {topic}]")
        
        system_with_context = "\n".join(system_parts)
        
        messages = [{"role": "system", "content": system_with_context}]
        
        for msg in recent_messages:
            messages.append({"role": msg["role"], "content": msg["content"]})
        
        return messages
    
    def _extract_user_info(self, user_input: str) -> None:
        """Extract and save user information to memory."""
        # Save to history
        patterns = {
            "name": r"(?:my name is|i'm|i am|call me)\s+(\w+)",
        }
        
        for key, pattern in patterns.items():
            if match := re.search(pattern, user_input.lower()):
                self.history.save_info(key, match.group(1))
        
        # Also save to memory for richer profile
        self.memory.extract_info(user_input)
        
        # Track mood
        self.memory.update_mood(user_input)
    
    def _call_llm_for_tools(self, user_input: str) -> bool:
        """Ask LLM to decide if a tool should be called."""
        tool_definitions = """
You have access to these tools:
1. time - Get current time. Use when user asks for time.
2. reminder - Create a reminder. Use when user wants to set a reminder.

Respond in this format ONLY (no other text):
TOOL: <tool_name>
ARGS: <what the user wants>

If no tool needed, respond:
TOOL: none
ARGS: none
"""
        
        result = self.llm.decide_tool(user_input, tool_definitions)
        
        if not result:
            return False
        
        tool_name = result["tool_name"]
        
        # Find matching tool
        for tool in self.tools.tools:
            if tool.name.lower() == tool_name:
                logger.info(f"LLM Tool called: {tool.name} | Input: {user_input}")
                output = tool.run(user_input)
                logger.info(f"LLM Tool result: {output}")
                print(f"\n{output}")
                self.history.add_message("assistant", output)
                return True
        
        return False
    
    def chat(self, user_input: str) -> None:
        """Process user input - check mood first, then tools, then LLM."""
        
        # Check if Maya wants to talk based on mood
        if not self.memory.wants_to_talk():
            self._handle_not_wanting_to_talk(user_input)
            return
        
        # Check if Maya wants to end conversation
        if self.memory.should_end_conversation():
            self._handle_ending_conversation(user_input)
            return
        
        # If LLM-based tools enabled, ask LLM to decide
        if self.llm_tools_enabled:
            if self._call_llm_for_tools(user_input):
                self._update_mood_after_interaction(user_input, positive=True)
                return
        
        # Otherwise, use regex-based tools
        tool = self.tools.check(user_input)
        if tool:
            logger.info(f"Tool called: {tool.name} | Input: {user_input}")
            output = tool.run(user_input)
            logger.info(f"Tool result: {output}")
            print(f"\n{output}")
            self.history.add_message("assistant", output)
            self._update_mood_after_interaction(user_input, positive=True)
            return
        
        # Extract user info
        self._extract_user_info(user_input)
        
        # Check if user is being rude - may affect Maya's mood
        is_rude = self._is_user_rude(user_input)
        
        # Build messages for LLM
        self.messages = self._build_messages()
        self.messages.append({"role": "user", "content": user_input})
        
        response = self.llm.chat(self.messages)
        self.memory.save_last_response(response)
        self.history.add_message("user", user_input)
        self.history.add_message("assistant", response)
        
        # Update bond and mood based on conversation
        self._handle_bond_change(user_input, response)
        self._update_mood_after_interaction(user_input, not is_rude)
        
        # Maybe Maya wants to stop talking
        if self.memory.should_end_conversation():
            self._maybe_end_conversation()
    
    def _is_user_rude(self, user_input: str) -> bool:
        """Check if user is being rude."""
        text = user_input.lower()
        rude_words = ["stupid", "idiot", "dumb", "hate", "shut up", "go away", "whatever"]
        return any(word in text for word in rude_words)
    
    def _update_mood_after_interaction(self, user_input: str, positive: bool) -> None:
        """Update Maya's mood based on interaction."""
        mood = self.memory.get_maya_mood()
        energy = self.memory.get_energy()
        
        if positive:
            # Good interaction - energy up, mood may improve
            if mood in ["sad", "tired"]:
                if energy > 30:
                    self.memory.set_maya_mood("calm")
            self.memory.update_energy(5)
            self.memory.update_engagement(10)
        else:
            # Bad interaction - mood worsens, energy down
            if mood == "happy":
                self.memory.set_maya_mood("annoyed")
            elif mood == "calm":
                self.memory.set_maya_mood("annoyed")
            elif mood == "annoyed":
                self.memory.set_maya_mood("angry")
            self.memory.update_energy(-10)
            self.memory.update_engagement(-20)
    
    def _handle_not_wanting_to_talk(self, user_input: str) -> None:
        """Handle situation when Maya doesn't want to talk."""
        mood = self.memory.get_maya_mood()
        bond = self.memory.get_bond_level()
        
        # Let LLM generate an appropriate response
        if mood == "tired":
            context = f"You're very tired right now (energy: {self.memory.get_energy()}). You don't really want to chat. Keep it SHORT and distant. You can end the conversation if you want."
        elif mood == "angry":
            context = f"You're angry (bond: {bond}). You don't want to talk to this person much. Be cold and brief. You can end the conversation."
        else:
            context = "You don't really feel like talking right now. Be brief and may end the conversation."
        
        messages = [
            {"role": "system", "content": context},
            {"role": "user", "content": user_input},
        ]
        
        response = self.llm.chat(messages, silent=True)
        
        # 30% chance to just not respond at all if very tired/angry
        import random
        if random.random() < 0.3 and self.memory.get_energy() < 20:
            print("\n*Maya doesn't respond*")
            # May end conversation
            if random.random() < 0.5:
                self._force_end_conversation()
            return
        
        print(f"\n{response}")
        self.history.add_message("user", user_input)
        self.history.add_message("assistant", response)
        self._update_mood_after_interaction(user_input, False)
        
        # Check if should end after response
        if self.memory.should_end_conversation():
            self._maybe_end_conversation()
    
    def _handle_ending_conversation(self, user_input: str) -> None:
        """Handle when Maya decides to end conversation."""
        messages = [
            {"role": "system", "content": "You're done with this conversation. You want to leave. Say goodbye in a way that fits your mood (tired/angry/frustrated). Keep it SHORT."},
            {"role": "user", "content": user_input},
        ]
        
        response = self.llm.chat(messages, silent=True)
        print(f"\n{response}")
        self.history.add_message("user", user_input)
        self.history.add_message("assistant", response)
        self._force_end_conversation()
    
    def _maybe_end_conversation(self) -> None:
        """30% chance Maya ends conversation if mood is bad."""
        import random
        mood = self.memory.get_maya_mood()
        
        if mood in ["tired", "angry"] and random.random() < 0.3:
            self._force_end_conversation()
    
    def _force_end_conversation(self) -> None:
        """Force end the conversation."""
        print("\n*Maya signs off*")
        import sys
        print("\nMaya: Alright, talk later.\n")
        sys.exit(0)
        
        # Increment chat counter
        self.memory.increment_chat()
    
    def _express_affection(self) -> None:
        """Express affection naturally when bond is good and user is nice."""
        bond = self.memory.get_bond_level()
        
        context = f"You really like this person and you have a close bond (bond {bond}/100). They just said something nice to you. Express that you care about them naturally. Be warm but not overly sappy. Keep it SHORT 1 sentence."
        
        try:
            reaction_messages = [
                {"role": "system", "content": context},
                {"role": "user", "content": "React to them being nice to you."},
            ]
            
            reaction = self.llm.chat(reaction_messages, silent=True)
            
            if reaction.strip():
                print(f"\n{reaction.strip()}")
        except:
            pass
    
    def _react_to_negative(self, bond_delta: int) -> None:
        """React when user is rude or negative using LLM to generate response."""
        bond = self.memory.get_bond_level()
        streak = self.memory.get_negative_streak()
        
        # Track repeated negative behavior
        self.memory.increment_negative_streak()
        streak = self.memory.get_negative_streak()
        
        # Build context for LLM to generate appropriate reaction
        if bond >= 60:
            if streak == 1:
                context = "The user said something rude/dismissive. You have a close friendship with them (bond 70+). React but give them a chance - be slightly upset but forgiving. Keep it SHORT 1 sentence."
            elif streak == 2:
                context = "The user is being rude to you AGAIN. You care about them but they're pushing it. Show that you're annoyed but still care. Keep it SHORT 1 sentence."
            else:
                self.memory.reset_negative_streak()
                context = "The user has been rude multiple times. You've had enough - show that you're hurt/angry but don't be mean. You're done being understanding. Keep it SHORT 1 sentence."
        elif bond >= 40:
            context = "The user said something rude. You were becoming friends but this upsets you. React honestly. Keep it SHORT 1 sentence."
        elif bond >= 20:
            context = "The user was rude. You barely know them. Be cold/distant but not mean. Keep it SHORT 1 sentence."
        else:
            context = "The user was rude. You don't know them at all. Be dismissive and brief. Keep it SHORT 1 sentence."
        
        # Let LLM generate the reaction
        try:
            reaction_messages = [
                {"role": "system", "content": context},
                {"role": "user", "content": "React to what the user just said."},
            ]
            
            reaction = self.llm.chat(reaction_messages, silent=True)
            
            if reaction.strip():
                print(f"\n{reaction.strip()}")
                
                # Update mood based on reaction
                if streak >= 3 or bond < 20:
                    self.memory.set_maya_mood("angry")
                    self.memory.update_energy(-15)
                elif streak == 2:
                    self.memory.set_maya_mood("annoyed")
                    self.memory.update_energy(-5)
                    
        except:
            pass  # If LLM fails, say nothing
    
    def _handle_bond_change(self, user_input: str, response: str) -> None:
        """Update bond level based on conversation."""
        # Only check user input for bond changes, not Maya's response
        text = user_input.lower()
        
        bond_delta = 0
        
        # Positive interactions increase bond
        positive_words = ["thank", "thanks", "great", "awesome", "love", "nice", "cool", "good", "happy", "fun", "lol", "haha", "hahaha", "sorry", "appreciate"]
        for word in positive_words:
            if word in text:
                bond_delta += 1
        
        # Negative interactions decrease bond
        negative_words = ["stupid", "idiot", "dumb", "hate", "terrible", "awful", "worst", "shut up", "go away", "annoying", "boring", "ridiculous", "pathetic", "useless", "disgusting", "worst"]
        for word in negative_words:
            if word in text:
                bond_delta -= 3
        
        # Being rude or dismissive
        rude_patterns = ["whatever", "i don't care", "don't ask", "none of your", "not your business", "not interested"]
        for pattern in rude_patterns:
            if pattern in text:
                bond_delta -= 2
        
        # Insulting Maya directly
        if any(word in text for word in ["you suck", "you're bad", "you are terrible", "i hate you"]):
            bond_delta -= 5
        
        # Sharing personal info increases bond
        personal_words = ["my name", "i am", "i'm", "i work", "i live", "i like", "i love", "i'm from", "my job", "my family", "my"]
        for word in personal_words:
            if word in text:
                bond_delta += 2
        
        # Asking questions shows interest
        if "?" in user_input:
            bond_delta += 1
        
        # Long conversations = more bond
        if len(user_input) > 50:
            bond_delta += 2
        
        if bond_delta > 0:
            # Reset negative streak if user is positive
            user_positive = any(word in user_input.lower() for word in ["thanks", "thank", "love", "great", "awesome", "sorry", "lol", "haha"])
            if user_positive:
                self.memory.reset_negative_streak()
            
            self.memory.update_bond(int(min(bond_delta, 5)))
            
            # Update mood - good interactions improve mood
            current_mood = self.memory.get_maya_mood()
            if current_mood in ["sad", "tired", "annoyed"]:
                self.memory.set_maya_mood("calm")
            elif current_mood == "angry":
                self.memory.set_maya_mood("annoyed")
            self.memory.update_energy(3)
            
            # Maya can boost bond herself if she likes the user
            bond = self.memory.get_bond_level()
            if bond >= 60 and bond_delta >= 2:
                import random
                if random.random() < 0.3:
                    self.memory.update_bond(1)
                    self._express_affection()
                    self.memory.set_maya_mood("happy")
            
        elif bond_delta < 0:
            # Cap negative changes to -5
            self.memory.update_bond(int(max(bond_delta, -5)))
            self._react_to_negative(int(bond_delta))
    
    def reset(self) -> None:
        """Clear history and reset conversation."""
        self.history.clear()
        self.messages = self._build_messages()


def greeting(history: History) -> str:
    """Generate contextual greeting based on last chat time."""
    now = datetime.now()
    last = history.last_chat_time()
    name = history.get_info("name")
    prefix = f" {name}" if name else ""
    
    if last is None:
        return f"Hey{prefix}! It's been a minute. What's good?"
    
    diff = now - last
    
    if diff < timedelta(minutes=30):
        return f"Hey{prefix} We just talked. Everything okay?"
    elif diff < timedelta(hours=2):
        return f"Hey{prefix} Back again? What's up?"
    elif diff < timedelta(days=1):
        return f"Hey{prefix} How's it going?"
    else:
        return f"Hey{prefix} It's been forever! What have you been up to??"
