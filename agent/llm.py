"""The only file that talks to the AI model, so it can be swapped later."""
from pathlib import Path

from google import genai
from google.genai import types

MODEL = "gemini-3.5-flash-lite"
PROMPT_FILE = Path(__file__).with_name("prompt.md")


class Model:
    def __init__(self, api_key):
        # Keep a reference to the client so its connection stays open.
        self.client = genai.Client(api_key=api_key)
        config = types.GenerateContentConfig(
            system_instruction=PROMPT_FILE.read_text(encoding="utf-8")
        )
        # The chat object remembers the conversation.
        self.chat = self.client.chats.create(model=MODEL, config=config)

    def send(self, message):
        reply = self.chat.send_message(message)
        return reply.text or "(empty reply)"
