#!/usr/bin/env python3
"""
LLM module - Handles all LLM interactions.
"""

import ollama
import logging
import re
from typing import Optional

logger = logging.getLogger("MAYA")


class LLM:
    """Handles LLM interactions."""
    
    def __init__(
        self,
        model: str,
        temperature: float = 0.8,
        max_tokens: int = 200,
    ) -> None:
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
    
    def chat(self, messages: list[dict], silent: bool = False) -> str:
        """Send messages to LLM and return response."""
        try:
            response = ""
            for chunk in ollama.chat(
                model=self.model,
                messages=messages,
                options={
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                },
                stream=True,
            ):
                if content := chunk.get("message", {}).get("content"):
                    if not silent:
                        print(content, end="", flush=True)
                    response += content
            
            if not silent:
                print()
            return response
            
        except Exception as e:
            logger.error(f"LLM chat error: {e}")
            return f"Oops: {e}"
    
    def decide_tool(
        self,
        user_input: str,
        tool_definitions: str,
    ) -> Optional[dict]:
        """Ask LLM to decide which tool to use."""
        messages = [
            {"role": "system", "content": tool_definitions},
            {"role": "user", "content": user_input},
        ]
        
        try:
            response = ""
            for chunk in ollama.chat(
                model=self.model,
                messages=messages,
                options={"temperature": 0.3, "num_predict": 100},
                stream=True,
            ):
                if content := chunk.get("message", {}).get("content"):
                    response += content
            
            logger.info(f"LLM tool decision: {response}")
            
            # Parse LLM response
            tool_match = re.search(r"TOOL:\s*(\w+)", response, re.IGNORECASE)
            if not tool_match:
                return None
            
            tool_name = tool_match.group(1).lower()
            
            if tool_name == "none":
                return None
            
            return {"tool_name": tool_name, "raw_response": response}
            
        except Exception as e:
            logger.error(f"LLM tool decision failed: {e}")
            return None
