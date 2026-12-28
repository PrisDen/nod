"""The only file that talks to the AI model, so it can be swapped later."""
from pathlib import Path

from google import genai
from google.genai import types

MODEL = "gemini-3.5-flash-lite"
PROMPT_FILE = Path(__file__).with_name("prompt.md")


class Model:
    def __init__(self, api_key, tools):
        self.client = genai.Client(api_key=api_key)
        declarations = [
            types.FunctionDeclaration(
                name=name,
                description=tool["description"],
                parameters_json_schema=tool["parameters"],
            )
            for name, tool in tools.items()
        ]
        self.config = types.GenerateContentConfig(
            system_instruction=PROMPT_FILE.read_text(encoding="utf-8"),
            tools=[types.Tool(function_declarations=declarations)],
        )
        self.restore([])

    def snapshot(self):
        return list(self.chat.get_history())

    def restore(self, history):
        self.chat = self.client.chats.create(
            model=MODEL, config=self.config, history=history
        )

    def send(self, message):
        """Send your words. Returns (text, tool_requests)."""
        return self._read(self.chat.send_message(message))

    def send_results(self, results):
        """Send back what the tools did. Returns (text, tool_requests)."""
        parts = [
            types.Part(
                function_response=types.FunctionResponse(
                    id=call.id, name=call.name, response=result
                )
            )
            for call, result in results
        ]
        return self._read(self.chat.send_message(parts))

    def _read(self, reply):
        if reply.function_calls:
            return "", reply.function_calls
        return reply.text or "(empty reply)", []