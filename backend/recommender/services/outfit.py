import json
from .pinterest import get_pinterest_images
from .mystic import generate_mystic_image_base64
from openai import OpenAI
import os
import re
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize OpenAI client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    organization=os.getenv("OPENAI_ORGANIZATION")
)

def recommend_outfit(query, occasion="", theme="", colors_list=None, pair_override=None, base_recommendation=None):
    """
    Generate a structured outfit recommendation with hairstyle.
    Does not ask user for body type, gender, or hair color.
    """

    if base_recommendation:
        rec = base_recommendation.copy()
        if pair_override:
            rec["pair_with"].append(pair_override)
        return rec

    prompt = f"""
    You are a professional stylist.
    Return ONLY valid JSON in this format:
    {{
        "item": "main clothing piece",
        "pair_with": ["2-4 complementary items"],
        "colors": ["3-5 colors"],
        "notes": "short styling advice",
        "footwear": "recommended shoes",
        "accessories": ["list of accessories"],
        "hairstyle": "suggested hairstyle"
    }}

    Context:
    - Query: {query or "unspecified"}
    - Occasion: {occasion or "unspecified"}
    - Theme: {theme or "unspecified"}
    - Preferred Colors: {", ".join(colors_list) if colors_list else "unspecified"}
    - Pair override: {pair_override or "none"}

    Rules:
    - Do NOT ask user for gender, body type, skin tone, or hair color.
    - Always include a hairstyle that complements the outfit.
    """

    try:
        res = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Always output JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        rec = json.loads(res.choices[0].message.content)
    except Exception as e:
        print("GPT failed, using fallback:", e)
        rec = {
            "item": query or "versatile outfit",
            "pair_with": ["white blouse", "ankle boots", "crossbody bag"],
            "colors": ["blue", "white", "black"],
            "notes": "A safe fallback look.",
            "hairstyle": "Loose waves for a casual yet polished style"
        }

    if pair_override and pair_override not in rec["pair_with"]:
        rec["pair_with"].append(pair_override)

    # Build Pinterest search term
    search_parts = [rec["item"]] + rec["pair_with"] + rec.get("colors", [])
    search_term = " ".join(search_parts)
    pinterest = get_pinterest_images(search_term)

    rec["image_examples"] = pinterest["images"]
    rec["pinterest_search_url"] = pinterest["search_url"]

    # Generate Mystic image
    mystic_prompt = f"Full-body fashion photo of {rec['item']} with {', '.join(rec['pair_with'])}, in {', '.join(rec['colors'])}. Hairstyle: {rec.get('hairstyle','')}"
    mystic_img = generate_mystic_image_base64(mystic_prompt)
    if mystic_img:
        rec["image_examples"].append(mystic_img)

    return rec


def addedTweak_Recommend_Outfit(rec):
    """
    Rebuild images and Pinterest results when tweaks are applied.
    Hairstyle is preserved.
    """
    color_words = re.findall(
        r'\b(?:blue|nude|gold|black|white|red|green|pink|cream|beige|pastel)\b',
        rec["item"].lower() + " " + " ".join(rec["pair_with"]).lower()
    )

    search_parts = [rec["item"]] + rec["pair_with"] + list(set(color_words))
    if rec.get("notes"):
        search_parts.append(rec["notes"])
    if rec.get("hairstyle"):
        search_parts.append(rec["hairstyle"])

    search_term = " ".join(search_parts)
    pinterest = get_pinterest_images(search_term)

    rec["image_examples"] = pinterest["images"]
    rec["pinterest_search_url"] = pinterest["search_url"]

    mystic_prompt = f"Full-body fashion photo of {rec['item']} with {', '.join(rec['pair_with'])}, in {', '.join(rec['colors'])}. Hairstyle: {rec.get('hairstyle','')}"
    mystic_img = generate_mystic_image_base64(mystic_prompt)
    if mystic_img:
        rec["image_examples"].append(mystic_img)

    return rec
