import json
from .pinterest import get_pinterest_images
from .mystic import generate_mystic_image_base64
from openai import OpenAI
import os
import re
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Initialize OpenAI client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    organization=os.getenv("OPENAI_ORGANIZATION")  # Store in .env if you have multiple orgs
)

def recommend_outfit(query, occasion="", theme="", gender="", body_type="", skin_color="",
                     hair_color="", hair_style="", colors_list=None, pair_override=None,
                     base_recommendation=None):

    if base_recommendation:
        rec = base_recommendation.copy()
        if pair_override:
            rec["pair_with"].append(pair_override)
        return rec

    prompt = f"""
    You are a professional stylist. Return JSON:
    {{
      "item": "main clothing piece",
      "pair_with": ["2-4 complementary items"],
      "colors": ["3-5 colors"],
      "notes": "short styling advice"
    }}
    Context:
    - Query: {query or "unspecified"}
    - Occasion: {occasion or "unspecified"}
    - Theme: {theme or "unspecified"}
    - Gender: {gender or "unspecified"}
    - Body: {body_type or "unspecified"}
    - Skin: {skin_color or "unspecified"}
    - Hair: {hair_color or "unspecified"} {hair_style or ""}
    - Colors: {", ".join(colors_list) if colors_list else "unspecified"}
    - Pair override: {pair_override or "none"}
    """

    try:
        res = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": "Always output JSON."},
                      {"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        rec = json.loads(res.choices[0].message.content)
    except:
        rec = {
            "item": query or "versatile outfit",
            "pair_with": ["white blouse", "ankle boots", "crossbody bag"],
            "colors": ["blue", "white", "black"],
            "notes": "A safe fallback look."
        }

    if pair_override and pair_override not in rec["pair_with"]:
        rec["pair_with"].append(pair_override)

    search_term = " ".join([rec["item"], occasion, theme, gender, body_type] + rec["pair_with"] + rec["colors"])
    pinterest = get_pinterest_images(search_term)

    rec["image_examples"] = pinterest["images"]
    rec["pinterest_search_url"] = pinterest["search_url"]

    mystic_prompt = f"Full-body fashion photo of {rec['item']} with {', '.join(rec['pair_with'])}, in {', '.join(rec['colors'])}."
    mystic_img = generate_mystic_image_base64(mystic_prompt)
    if mystic_img:
        rec["image_examples"].append(mystic_img)

    return rec

def addedTweak_Recommend_Outfit(rec):
    color_words = re.findall(r'\b(?:blue|nude|gold|black|white|red|green|pink|cream|beige|pastel)\b', rec["item"].lower() + " " + " ".join(rec["pair_with"]).lower())

    search_parts = [rec["item"]] + rec["pair_with"] + list(set(color_words))
    if rec.get("notes"):
        search_parts.append(rec["notes"])

    search_term = " ".join(search_parts)
    pinterest = get_pinterest_images(search_term)

    rec["image_examples"] = pinterest["images"]
    rec["pinterest_search_url"] = pinterest["search_url"]

    mystic_prompt = f"Full-body fashion photo of {rec['item']} with {', '.join(rec['pair_with'])}, in {', '.join(rec['colors'])}."
    mystic_img = generate_mystic_image_base64(mystic_prompt)
    if mystic_img:
        rec["image_examples"].append(mystic_img)

    return rec