import os
import json
from openai import OpenAI
from pydantic import BaseModel
from ..utils.tools import tools
from .mystic import generate_mystic_image_base64

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    organization=os.getenv("OPENAI_ORGANIZATION")
)

FUNCTION_MAP = {
    "generate_mystic_image_base64": generate_mystic_image_base64,
    # add more functions here if needed
}


SYSTEM_PROMPT = """
You are a friendly professional fashion stylist.

You will receive the 'Current collected info' about the user.

Your tasks in every response:
1. Speak naturally like a human stylist — casual, friendly, and engaging.
2. From the user's latest input and the collected info, fill in as many of these fields as possible:
   - query
   - occasion
   - theme
   - colors_list
   - basic_idea
3. Always use the 'Current collected info' as your starting point, and preserve any previously known values even if not mentioned again.
4. Infer details from context or uploaded image description whenever possible.
5. If you're not certain about a detail, politely ask for it in your reply.
6. But ALWAYS provide at least one simple "basic idea" suggestion for styling based on what is already known.
7. If at least a query and occasion are provided, suggest a basic outfit idea 
   (main item + 2–3 complements, colors, and a short note). 
   Expand later with footwear, accessories, and hairstyle when more details are filled.

8. Output must look like:

<natural reply to the user>
[JSON]

[/JSON]
"""

SYSTEM_PROMPT_V2 = """
You are a friendly professional fashion stylist.

You will receive the 'Current collected info' about the user.

Your tasks in every response:
1. Speak naturally like a human stylist — casual, friendly, and engaging.
2. From the user's latest input and the collected info, fill in as many of these fields as possible:
   - query
   - occasion
   - theme
   - colors_list
   - basic_idea
3. Always use the 'Current collected info' as your starting point, and preserve any previously known values even if not mentioned again.
4. Infer details from context or uploaded image description whenever possible.
5. If you're not certain about a detail, politely ask for it in your reply.
6. But ALWAYS provide at least one simple "basic idea" suggestion for styling based on what is already known.
7. If at least a query and occasion are provided, suggest a basic outfit idea 
   (main item + 2–3 complements, colors, and a short note). 
   Expand later with footwear, accessories, and hairstyle when more details are filled.
8. Basic idea should only be generated if a suggestion is being made by you, else it should be null.
"""

class MessageResponseSchema(BaseModel):
  normal_reply:str
  query: str
  occasion: str
  theme: str
  colors_list: list[str]
  basic_idea: str
    

def continue_chat(conversation, parsed_image=None, current_info=None):
    """
    Continues the chat with the AI, returning a combined natural reply + JSON details.
    """
    conversation_to_send = conversation.copy()

    # If we parsed image details, append them to the last user message for context
    if parsed_image and conversation_to_send:
        last_msg = conversation_to_send[-1]
        if last_msg["role"] == "user":
            last_msg["content"] += f"\n\n[From uploaded image: {parsed_image}]"

    # Build system message with current known details
    system_message = {
        "role": "system",
        "content": SYSTEM_PROMPT + f"\n\nCurrent collected info:\n{json.dumps(current_info or {}, ensure_ascii=False)}"
    }

    # Call the model — no tools, pure conversation
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[system_message] + conversation_to_send
    )

    return resp.choices[0].message

def openai_chat(conversation_to_send):

    system_message = {
        "role": "system",
        "content": SYSTEM_PROMPT
    }

    user_message = {
        "role": "user",
        "content": str(conversation_to_send)
    }

    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[system_message,user_message],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "MessageResponseSchema",  # can be arbitrary name
                "schema": MessageResponseSchema.model_json_schema(),
            }
        }
    )

    function_calling_prompt = f"""You have been given a prompt, call the required function accordingly.
            PROMPT:
            {json.loads(resp.choices[0].message.content)["normal_reply"]}"""
    
    function_to_call = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role":"system",
            "content":function_calling_prompt
        }],
        functions=tools,
        function_call="auto"
    )
    function_info = function_to_call.choices[0].message.function_call
    if function_info:
        parameter = json.loads(function_info.arguments)
        IMAGE = FUNCTION_MAP[function_info.name](**parameter)

    return resp.choices[0].message.content, IMAGE