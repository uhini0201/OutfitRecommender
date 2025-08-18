import base64, json
from openai import OpenAI
import os

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def extract_clothing_description(image_file):
    b64 = base64.b64encode(image_file.read()).decode("utf-8")
    prompt = "Describe clearly the clothing items, colors, and notable accessories in this image."

    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
            ]
        }]
    )
    return res.choices[0].message.content.strip()


def extract_keywords(description: str):
    """Turn raw description into structured JSON."""
    system_prompt = """
    Extract key fashion items, colors, and accessories.
    Return JSON:
    {
      "main_item": "",
      "other_items": [],
      "colors_list": [],
      "pair_override": ""
    }
    """

    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": description}
        ],
        response_format={"type": "json_object"},
    )

    return json.loads(res.choices[0].message.content)
