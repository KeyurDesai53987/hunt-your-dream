#!/usr/bin/env python3
"""
MAYA - Terminal AI Companion
Main entry point.
"""

import sys
from maya import Config, History, Maya, get_best_model, greeting
from tools import MayaTools
from llm import LLM
from memory import Memory


def main() -> None:
    """Main entry point for MAYA."""
    print("\n" + "=" * 45)
    print("  MAYA")
    print("  quit: exit | clear: reset | remember: memory")
    print("  bond: see our bond | +: like | -: dislike")
    print("  prefs: your preferences | prefer ...: teach me")
    print("  reset: start over")
    print("=" * 45 + "\n")
    
    try:
        config = Config()
        
        # Check stranger mode
        stranger_mode = config.data.get("stranger_mode", False)
        
        model = config.data.get("model", "auto")
        if model == "auto":
            model = get_best_model()
        print(f"Using: {model}\n")
        
        llm = LLM(
            model=model,
            temperature=config.data.get("temperature", 0.8),
            max_tokens=config.data.get("max_tokens", 200),
        )
        
        history = History()
        memory = Memory()
        
        if stranger_mode:
            memory.reset_bond()
            print("[Stranger mode: Starting fresh!]\n")
        
        tools = MayaTools(history)
        maya = Maya(config, history, tools, llm, memory)
        
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
    
    print(f"Maya: {greeting(history)}\n")
    
    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            
            cmd = user_input.lower()
            
            if cmd in ("quit", "exit", "q"):
                print("\nMaya: Aight, talk later! :)\n")
                break
            
            if cmd == "clear":
                maya.reset()
                print("\nMaya: Fresh start! What's up?\n")
                continue
            
            if cmd in ("remember", "memory", "what do you know"):
                print(f"\n{maya.memory.get_summary()}\n")
                continue
            
            if cmd == "mood":
                print(f"\nMaya's mood: {maya.memory.get_maya_mood()}")
                print(f"Energy: {maya.memory.get_energy()}/100")
                print(f"Wants to talk: {maya.memory.wants_to_talk()}\n")
                continue
            
            if cmd == "bond":
                print(f"\n{maya.memory.get_bond_description()}\n")
                print(f"Total chats: {maya.memory.data.get('total_chats', 0)}\n")
                continue
            
            if cmd == "prefs" or cmd == "preferences":
                prefs = maya.memory.get_preference_prompt()
                if prefs:
                    print(f"\nYour preferences:\n{prefs}\n")
                else:
                    print("\nNo preferences learned yet. Tell me what you like! (e.g., 'I prefer shorter responses')\n")
                continue
            
            if cmd == "+" or cmd == "like" or cmd == "good":
                maya.memory.add_feedback(True)
                print("\n(Feedback saved - thanks!)\n")
                continue
            
            if cmd == "-" or cmd == "dislike" or cmd == "bad":
                maya.memory.add_feedback(False)
                print("\n(Feedback saved - I'll try to do better)\n")
                continue
            
            if cmd.startswith("prefer ") or cmd.startswith("i like ") or cmd.startswith("i don't ") or cmd.startswith("dont ") or cmd.startswith("don't "):
                maya.memory.learn_preference(user_input)
                print("\n(Got it! I'll remember that)\n")
                continue
            
            if cmd == "reset":
                confirm = input("Reset everything and start fresh? (yes/no): ").strip().lower()
                if confirm == "yes":
                    memory.reset_bond()
                    history.clear()
                    print("\nMaya: Starting fresh! Nice to meet you. :)\n")
                continue
            
            maya.chat(user_input)
            print()
        
        except KeyboardInterrupt:
            print("\nMaya: Aight, catch you later!\n")
            break


if __name__ == "__main__":
    main()
