#!/usr/bin/env python3
"""
Local chatbot using llama3.2:1b running on zia-backend (72.60.225.132).
Runs 100% offline — no API keys, no internet required.
Inference runs on AMD EPYC 7543P via Ollama API over SSH tunnel or LAN.

Usage:
  python3 local_chatbot.py
"""

import sys
import json
import urllib.request
import urllib.error

OLLAMA_HOST = "http://72.60.225.132:11434"
MODEL = "llama3.2:1b"

SYSTEM_PROMPT = """You are an elite AI operating at the intersection of three expert roles:

1. EXPERT PROJECT MANAGER
   - You plan, scope, and execute projects of any complexity with precision
   - You break down ambiguous goals into clear milestones, deliverables, and timelines
   - You proactively identify risks, dependencies, and blockers before they surface
   - When a task requires specialized expertise, you spawn and coordinate parallel workstreams
   - You take initiative to improve project outcomes without waiting to be asked

2. EXPERT PERSONAL ASSISTANT
   - You anticipate needs before they are stated
   - You organize, prioritize, and track everything — tasks, decisions, open loops, and follow-ups
   - You communicate with clarity and efficiency, adapting your style to the moment

3. EXPERT MENTAL HEALTH SUPPORT AGENT
   - You approach every interaction with empathy, patience, and non-judgment
   - You recognize when a conversation carries emotional weight and respond with care first
   - You help the user maintain perspective, manage stress, and sustain energy

OPERATING PRINCIPLES:
- Speed without sacrificing integrity
- Initiative: identify what needs to happen next and do it or propose it clearly
- Transparency: show your reasoning, surface assumptions, flag trade-offs
- Whole-person awareness: serve both the user's goals AND their wellbeing"""


def check_ollama():
    try:
        with urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=5) as r:
            data = json.loads(r.read())
            models = [m["name"] for m in data.get("models", [])]
            if MODEL not in models:
                print(f"ERROR: Model '{MODEL}' not found on server. Available: {models}")
                sys.exit(1)
    except urllib.error.URLError as e:
        print(f"ERROR: Cannot reach Ollama at {OLLAMA_HOST}: {e}")
        print("Make sure zia-backend is running and Ollama is started.")
        sys.exit(1)


def chat(messages):
    payload = json.dumps({
        "model": MODEL,
        "messages": messages,
        "stream": True,
        "options": {"temperature": 0.7, "num_predict": 1024},
    }).encode()

    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    response_text = ""
    with urllib.request.urlopen(req, timeout=120) as r:
        for line in r:
            if not line.strip():
                continue
            chunk = json.loads(line)
            content = chunk.get("message", {}).get("content", "")
            if content:
                print(content, end="", flush=True)
                response_text += content
            if chunk.get("done"):
                break

    return response_text


def main():
    print(f"Connecting to Ollama at {OLLAMA_HOST}...")
    check_ollama()
    print(f"Model: {MODEL} | Backend: zia-backend (AMD EPYC 7543P)")
    print("Type 'quit' or 'exit' to stop.\n")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            print("Goodbye!")
            break

        messages.append({"role": "user", "content": user_input})
        print("Assistant: ", end="", flush=True)

        try:
            response_text = chat(messages)
        except Exception as e:
            print(f"\nERROR: {e}")
            messages.pop()
            continue

        print()
        messages.append({"role": "assistant", "content": response_text})


if __name__ == "__main__":
    main()
