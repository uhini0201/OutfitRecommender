import os, json
from openai import OpenAI
from django.conf import settings

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), organization=os.getenv("OPENAI_ORGANIZATION"))

SYSTEM_PROMPT = """
You are a friendly professional fashion stylist.
- Speak conversationally.
- Ask missing questions naturally.
- If enough info, call `recommend_outfit`.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "recommend_outfit",
            "description": "Generate complete outfit recommendation",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "occasion": {"type": "string"},
                    "theme": {"type": "string"},
                    "gender": {"type": "string"},
                    "body_type": {"type": "string"},
                    "skin_color": {"type": "string"},
                    "hair_color": {"type": "string"},
                    "hair_style": {"type": "string"},
                    "colors_list": {"type": "array", "items": {"type": "string"}},
                    "pair_override": {"type": "string"},
                },
            },
        }
    }
]

def continue_chat(conversation, parsed_image=None):
    """Send conversation to GPT and return assistant reply or outfit recommendation."""
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "system", "content": SYSTEM_PROMPT}] + conversation,
        tools=TOOLS,
        tool_choice="auto",
    )

    return resp.choices[0].message

