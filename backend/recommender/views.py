import os
import io
import json
import time
import base64
import requests
import urllib.parse
from bs4 import BeautifulSoup
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from dotenv import load_dotenv
from openai import OpenAI

# Load env
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), organization=os.getenv("OPENAI_ORGANIZATION"))
FREEPIK_API_KEY = os.getenv("FREEPIK_API_KEY")

# In-memory session store (swap for DB/redis in production)
chat_sessions = {}

# -------------------------
# Main free-flow endpoint
# -------------------------
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json

@csrf_exempt
def chat_recommend(request):
    # --- Get session ---
    session = request.session.get("outfit_session", {})
    user_message = request.POST.get("message", "").strip()

    # --- Define required fields & questions ---
    required_fields = ["occasion", "theme", "gender", "body_type", "skin_color", "hair_color", "hair_style"]
    questions = {
        "occasion": "What's the occasion (date, office, party, casual)?",
        "theme": "Do you have a vibe/theme in mind (casual, chic, elegant, streetwear)?",
        "gender": "Do you identify your fashion preference as more masculine, feminine, or androgynous?",
        "body_type": "Can I ask about your body type? (slim, athletic, curvy, etc.)",
        "skin_color": "What’s your skin tone? (fair, medium, olive, dark, etc.)",
        "hair_color": "What’s your hair color?",
        "hair_style": "How’s your hairstyle usually? (short, long, wavy, curly, etc.)"
    }

    # --- First user message: interpret it ---
    if user_message:
        parsed = interpret_message(user_message, session)  # ✅ pass session too
        for k, v in parsed.items():
            if v and not session.get(k):
                session[k] = v
        session["last_user_message"] = user_message
        session["query"] = parsed.get("query", user_message)


    # --- Find missing fields ---
    missing_fields = [f for f in required_fields if not session.get(f)]
    print("🧩 Missing fields right now:", missing_fields)

    if missing_fields:
        next_field = missing_fields[0]
        question_text = questions.get(next_field, "Can you tell me more?")
        print(f"❓ Asking: {question_text}")
        request.session["outfit_session"] = session
        return JsonResponse({
            "ask": str(question_text),   # ensure it's a plain string
            "session": session
        })


    # --- If nothing missing, generate recommendation ---
    recommendation = recommend_outfit(
        query=session.get("query", user_message or "Outfit"),
        occasion=session.get("occasion", ""),
        theme=session.get("theme", ""),
        gender=session.get("gender", ""),
        body_type=session.get("body_type", ""),
        skin_color=session.get("skin_color", ""),
        hair_color=session.get("hair_color", ""),
        hair_style=session.get("hair_style", ""),
        colors_list=session.get("colors_list", []),
        pair_override=session.get("pair_override", "")
    )

    request.session["outfit_session"] = session
    return JsonResponse({
        "recommendation": recommendation,
        "session": session
    })






# --- Helper for generating and returning recommendations ---
def make_recommendation_response(session):
    recommendation = recommend_outfit(
        query=session.get("query", ""),
        occasion=session.get("occasion", ""),
        theme=session.get("theme", ""),
        gender=session.get("gender", ""),
        body_type=session.get("body_type", ""),
        skin_color=session.get("skin_color", ""),
        hair_color=session.get("hair_color", ""),
        hair_style=session.get("hair_style", ""),
        colors_list=session.get("colors_list", []),
        pair_override=session.get("pair_override", None),
    )
    session["recommendation"] = recommendation
    chat_sessions[session["id"]] = session

    return JsonResponse({
        "done": True,
        "reply": "Here’s a personalized outfit suggestion for you ✨",
        "recommendations": recommendation,
        "follow_up": "Would you like me to refine it (e.g., colors, accessories, or a different vibe)?"
    })


# -------------------------
# Helpers: interpretation
# -------------------------


def interpret_message(user_message, session):
    system_prompt = """
    You are a fashion assistant.
    Extract structured details from the user’s message into JSON.

    Rules:
    - Only fill a field if the user explicitly provides or strongly implies it in THIS message.
    - Do NOT overwrite existing session values unless the user clearly updates them.
    - If the user doesn’t mention a field, return it empty ("", []).
    - A single user message may fill multiple fields.

    Fields to extract:
    {
      "occasion": "",
      "theme": "",
      "gender": "",
      "body_type": "",
      "skin_color": "",
      "hair_color": "",
      "hair_style": "",
      "main_item": "",
      "colors_list": [],
      "pair_override": ""
    }
    """

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            response_format={"type": "json_object"},
            temperature=0.0,
        )

        parsed = json.loads(response.choices[0].message.content)

        # 🔄 Merge with session (don’t overwrite unless explicit)
        for key, value in parsed.items():
            if value not in ("", [], None):
                session[key] = value
            elif key not in session:
                session[key] = "" if key != "colors_list" else []

        # Always store last user message
        session["last_user_message"] = user_message

        # Build query string
        query_parts = []
        if session.get("main_item"):
            query_parts.append(session["main_item"])
        if session.get("colors_list"):
            query_parts.extend(session["colors_list"])
        if session.get("pair_override"):
            query_parts.append(session["pair_override"])

        session["query"] = ", ".join(query_parts)

        print("🔍 GPT parsed:", json.dumps(parsed, indent=4))
        print("🧵 Session state:", json.dumps(session, indent=4))

        return session

    except Exception as e:
        print("⚠️ interpret_message() failed:", e)
        return session





def detect_intent_from_session(session):
    if session.get("_detected_intent") == "get_recommendation":
        return "get_recommendation"

    last = session.get("last_user_message", "").lower().strip()

    trigger_phrases = [
        "recommend", "what should i wear", "show me", "suggest",
        "give me a look", "i want a look"
    ]

    confirm_phrases = ["yes", "yeah", "yep", "sure", "ok", "okay", "please do", "now"]

    if any(p in last for p in trigger_phrases) or last in confirm_phrases:
        return "get_recommendation"

    return None



# -------------------------
# Recommendation flow
# -------------------------
def recommend_outfit(
    query,
    occasion="",
    theme="",
    gender="",
    body_type="",
    skin_color="",
    hair_color="",
    hair_style="",
    colors_list=None,
    pair_override=None,
    base_recommendation=None
):
    """
    Produces a complete recommendation dict.
    - Calls LLM for stylist suggestion
    - Fetches Pinterest examples
    - Generates Mystic image (if enabled)
    """

    # If we already have a base recommendation, just enrich it
    if base_recommendation:
        rec = base_recommendation.copy()
        if pair_override:
            rec["pair_with"].append(pair_override)
        return rec

    # 📝 Stronger stylist prompt
    prompt = f"""
    You are a professional fashion stylist.
    Create a JSON outfit recommendation with this structure:
    {{
      "item": "main clothing piece",
      "pair_with": ["2-4 complementary items"],
      "colors": ["3-5 color suggestions"],
      "notes": "short styling advice (1–2 sentences)"
    }}

    Context:
    - User query: {query or "unspecified"}
    - Occasion: {occasion or "unspecified"}
    - Theme: {theme or "unspecified"}
    - Gender: {gender or "unspecified"}
    - Body type: {body_type or "unspecified"}
    - Skin tone: {skin_color or "unspecified"}
    - Hair: {hair_color or "unspecified"} {hair_style or ""}
    - Preferred colors: {", ".join(colors_list) if colors_list else "unspecified"}
    - Forced pairing: {pair_override or "none"}

    Rules:
    - Always build a full look (never just 1 item).
    - If pair_override exists, include it inside "pair_with".
    - Colors must respect user’s skin/hair/body context.
    - Keep "notes" practical and concise.
    - Output ONLY JSON.
    """

    try:
        chat_response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a stylist. Always output valid JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.7,
        )

        rec = json.loads(chat_response.choices[0].message.content.strip())

    except Exception as e:
        print("⚠️ LLM failed, fallback:", e)
        rec = {
            "item": query or "versatile outfit",
            "pair_with": ["white blouse", "ankle boots", "crossbody bag"],
            "colors": ["denim blue", "white", "black"],
            "notes": "A safe, stylish fallback look."
        }

    # ✅ Ensure minimum structure
    rec.setdefault("item", query or "versatile outfit")
    if not rec.get("pair_with"):
        rec["pair_with"] = ["statement jacket", "classic sneakers"]
    if not rec.get("colors"):
        rec["colors"] = ["black", "white", "grey"]

    # Enforce pair override
    if pair_override and pair_override not in rec["pair_with"]:
        rec["pair_with"].append(pair_override)

    # 🔍 Build search term
    search_parts = [rec["item"], occasion, theme, gender, body_type] + rec["pair_with"] + rec["colors"]
    search_term = " ".join([p for p in search_parts if p])
    pinterest_data = get_pinterest_images(search_term)

    rec["image_examples"] = pinterest_data["images"]
    rec["pinterest_search_url"] = pinterest_data["search_url"]

    # 🎨 Mystic AI image
    mystic_prompt = (
        f"Full-body photorealistic fashion photo: person wearing {rec['item']} "
        f"paired with {', '.join(rec['pair_with'])}, styled in {', '.join(rec['colors'])}. "
        f"Occasion: {occasion}. Theme: {theme}. Gender: {gender}. Body type: {body_type}. "
        f"Skin tone: {skin_color}. Hair: {hair_color} {hair_style}."
    )
    mystic_image = generate_mystic_image_base64(mystic_prompt)
    if mystic_image:
        rec["image_examples"].append(mystic_image)

    return rec



# -------------------------
# Image analysis helpers
# -------------------------
def extract_clothing_description(image_file):
    """
    Sends the uploaded image to the OpenAI image-capable chat completion to get a clothing description.
    Uses a data URL to embed image bytes. Returns plain text description.
    """
    # read bytes
    img_bytes = image_file.read()
    b64 = base64.b64encode(img_bytes).decode("utf-8")
    prompt = "Describe clearly the clothing items, colors, and notable accessories in this image."

    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
            ]
        }],
        temperature=0.0,
    )

    desc = res.choices[0].message.content.strip()
    return desc


def extract_keywords(description: str):
    """
    Extract fashion-related keywords from image descriptions or metadata.
    Returns dict to be merged into session.
    """
    system_prompt = """
    You are a fashion parser. Extract key fashion items, colors, and accessories from the given description.
    Return ONLY JSON in this format:
    {
      "main_item": "",
      "other_items": [],
      "colors_list": [],
      "pair_override": ""
    }
    - main_item: the single most important clothing piece (e.g., "blue denim jeans")
    - other_items: all other detected fashion items (tops, shoes, bags, jackets)
    - colors_list: distinct color names
    - pair_override: if a standout complementary item is detected (like "red heels")
    """

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": description}
            ],
            response_format={"type": "json_object"},
            temperature=0.0,
        )

        parsed = json.loads(response.choices[0].message.content)
        print("🎨 Extracted from image:", json.dumps(parsed, indent=4))
        return parsed

    except Exception as e:
        print("⚠️ extract_keywords() failed:", e)
        return {"main_item": "", "other_items": [], "colors_list": [], "pair_override": ""}


# -------------------------
# Pinterest scraping
# -------------------------
def get_pinterest_images(search_term, limit=5):
    query = urllib.parse.quote(search_term)
    url = f"https://www.pinterest.com/search/pins/?q={query}"
    try:
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")
        images = []
        for img in soup.find_all("img", src=True):
            src = img["src"]
            # collect small preview images first
            if "236x" in src or "474x" in src or "736x" in src:
                images.append(src)
            if len(images) >= limit:
                break
    except Exception as e:
        print(f"Pinterest fetch error: {e}")
        images = []
    return {"images": images, "search_url": url}


# -------------------------
# Freepik Mystic image gen
# -------------------------
def generate_mystic_image_base64(prompt):
    """
    Create task, poll until ready, fetch, and return a data URL base64 string (or None).
    NOTE: this may block while polling. Consider running asynchronously in production.
    """
    if not FREEPIK_API_KEY:
        return None

    try:
        create_url = "https://api.freepik.com/v1/ai/mystic"
        headers = {"Content-Type": "application/json", "Accept": "application/json", "x-freepik-api-key": FREEPIK_API_KEY}
        payload = {"prompt": prompt, "resolution": "1k", "aspect_ratio": "widescreen_16_9"}
        res = requests.post(create_url, json=payload, headers=headers, timeout=30)
        res.raise_for_status()
        task_id = res.json().get("data", {}).get("task_id")
        if not task_id:
            print("No task_id returned from Mystic.")
            return None

        status_url = f"https://api.freepik.com/v1/ai/mystic/{task_id}"
        while True:
            poll = requests.get(status_url, headers={"x-freepik-api-key": FREEPIK_API_KEY}, timeout=15)
            poll.raise_for_status()
            data = poll.json().get("data", {})
            status = data.get("status")
            if status == "COMPLETED":
                generated = data.get("generated", [])
                if generated:
                    image_url = generated[0]
                    img_resp = requests.get(image_url, timeout=15)
                    img_resp.raise_for_status()
                    return f"data:image/jpeg;base64,{base64.b64encode(img_resp.content).decode('utf-8')}"
                return None
            elif status in ["FAILED", "CANCELLED"]:
                print(f"Mystic generation {status}")
                return None
            time.sleep(2)
    except Exception as e:
        print(f"Mystic API error: {e}")
        return None
