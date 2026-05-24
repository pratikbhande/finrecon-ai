import json
import logging
from typing import Any

import anthropic

logger = logging.getLogger(__name__)


class StreamingHandler:
    def __init__(self, client: anthropic.AsyncAnthropic) -> None:
        self.client = client

    async def stream_resolution(
        self,
        model: str,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
        on_text: Any | None = None,
    ) -> dict:
        collected_text = ""

        async with self.client.messages.stream(
            model=model,
            max_tokens=1024,
            temperature=0,
            system=[
                {
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=tools,
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                collected_text += text
                if on_text:
                    on_text(text)

            final_message = await stream.get_final_message()

        if final_message.stop_reason == "max_tokens":
            logger.warning("Streaming response truncated at max_tokens")

        return {
            "message": final_message,
            "collected_text": collected_text,
            "stop_reason": final_message.stop_reason,
            "usage": {
                "input": final_message.usage.input_tokens,
                "output": final_message.usage.output_tokens,
            },
            "request_id": final_message._request_id,
        }
