"""Gemini wrapper that mimics the Anthropic client interface for the pipeline."""

import time

import google.generativeai as genai


class GeminiResponse:
    def __init__(self, text):
        self.text = text


class GeminiContent:
    def __init__(self, text):
        self._items = [GeminiResponse(text)]

    def __getitem__(self, idx):
        return self._items[idx]


class GeminiResult:
    def __init__(self, text):
        self.content = GeminiContent(text)


class GeminiMessages:
    """Mimics client.messages.create() with rate limiting."""
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel("gemini-3.1-flash-lite-preview")
        self._last_call = 0
        self._min_interval = 4.5  # ~13 RPM, safely under 15 RPM limit

    def create(self, model=None, max_tokens=None, messages=None, **kwargs):
        # Rate limit
        elapsed = time.time() - self._last_call
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)

        prompt = messages[0]["content"] if messages else ""
        response = self._model.generate_content(prompt)
        self._last_call = time.time()
        return GeminiResult(response.text)


class GeminiClient:
    """Drop-in replacement for anthropic.Anthropic() in the pipeline."""
    def __init__(self, api_key: str):
        self.messages = GeminiMessages(api_key)
