import os
import io
import json
from openai import OpenAI
import base64
import urllib.parse
import requests
import re
import time
from difflib import get_close_matches
from bs4 import BeautifulSoup
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.files.uploadedfile import InMemoryUploadedFile
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Initialize OpenAI client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    organization=os.getenv("OPENAI_ORGANIZATION")  # Store in .env if you have multiple orgs
)
FREEPIK_API_KEY = os.getenv("FREEPIK_API_KEY")

# Temporary in-memory store for chat sessions
chat_sessions = {}

@csrf_exempt
def chat_recommend(request):
    session_id = request.GET.get("session_id", "default")

    if request.method == "POST":
        user_message = request.POST.get("message", "").strip().lower()
        

        # Get or create session
        session = chat_sessions.get(session_id, {
            "query": "",
            "occasion": "",
            "theme": "",
            "skin_color": "",
            "hair_color": "",
            "hair_style": "",
            "step": 0,
            "recommendation": None
        })

        step = session["step"]

        # === Step-by-step outfit Q&A ===
        if step == 0:
            session["query"] = user_message or "[Image provided]"
            session["step"] += 1
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "Got it! What's the occasion for this outfit?"})

        elif step == 1:
            session["occasion"] = user_message
            session["step"] += 1
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "Nice! Do you have a theme in mind?"})

        elif step == 2:
            session["theme"] = user_message
            session["step"] = 3  # next step asks about image
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "Do you want to upload an image of your outfit idea? (yes/no)"})

        elif step == 3:
            user_reply = user_message.lower()
            if user_reply in ["yes", "y"]:
                session["step"] = 3.1
                chat_sessions[session_id] = session
                return JsonResponse({"reply": "Great! Please upload your image now."})
            else:
                # Skip image upload
                session["step"] = 4
                chat_sessions[session_id] = session
                return JsonResponse({"reply": "No problem! What’s your skin color?"})

        elif step == 3.1:
            image_file = request.FILES.get("image")
            if not image_file:
                return JsonResponse({"reply": "Please upload an image to continue or type 'skip' to move on."})

            # Extract clothing/feature description from image
            image_description = extract_clothing_description(image_file)
            image_keywords = extract_keywords(image_description)

            # Merge with any existing text query
            query = session.get("query", "")
            if query:
                query = f"{query}, {image_keywords}" if image_keywords else query
            else:
                query = image_keywords or "[Image provided]"

            session["query"] = query
            session["step"] = 4  # move to skin color
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "Got it! What’s your skin color?"})




    

        # elif step == 3:
        #     session["image_file"] = user_message
        #     session["step"] += 1
        #     chat_sessions[session_id] = session
        #     return JsonResponse({"reply": "Got it. What’s your skin color?"})

        elif step == 4:
            session["skin_color"] = user_message
            session["step"] += 1
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "Thanks. What’s your hair color?"})

        elif step == 5:
            session["hair_color"] = user_message
            session["step"] += 1
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "How would you describe your hair style or haircut?"})

        elif step == 6:
            session["hair_style"] = user_message

            # Generate recommendation immediately
            recommendation = recommend_outfit(
                query=session["query"],
                occasion=session["occasion"],
                theme=session["theme"],
                skin_color=session["skin_color"],
                hair_color=session["hair_color"],
                hair_style=session["hair_style"]
            )

            session["recommendation"] = recommendation
            session["step"] = 8  # jump to follow-up
            chat_sessions[session_id] = session
            return JsonResponse({
                "done": True,
                "reply": "Here’s your personalized outfit recommendation!",
                "recommendations": recommendation,
                "follow_up": "Do you want to change anything in this recommendation?"
            })

        elif step == 8:  # After first recommendation
            if user_message in ["yes", "y", "yeah", "yep"]:
                session["step"] = 9  # Ask what to change
                chat_sessions[session_id] = session
                return JsonResponse({"reply": "Sure! What would you like to change? (e.g., occasion, theme, colors, etc.)"})
            else:
                session["step"] = 0
                chat_sessions[session_id] = session
                return JsonResponse({"reply": "Alright, let’s start fresh! What’s your main outfit piece?"})

        elif step == 9:
            if user_message in ["yes", "y", "yeah", "yep"]:
                return JsonResponse({"reply": "No problem! Tell me what you’d like to tweak (e.g., add black heels, change red to blue)."})

            keyword_map = {
                "occasion": ["wedding", "party", "casual", "formal", "interview", "beach", "office", "summer", "winter"],
                "theme": ["vintage", "sporty", "bohemian", "minimalist", "edgy", "chic", "glam", "streetwear", "preppy"],
                "skin_color": ["fair", "light", "medium", "tan", "olive", "brown", "dark"],
                "hair_color": ["blonde", "brunette", "black", "red", "grey", "auburn"],
                "hair_style": ["curly", "straight", "wavy", "short", "long", "bob", "buzzcut", "braided"],
                "pair_override": ["heels", "sandals", "boots", "flats", "shoes", "sneakers", "loafers", "pumps", "mules"],
                "colors_list": ["black", "white", "red", "blue", "green", "yellow", "purple", "pink", "orange", "brown", "grey", "nude", "pastel", "emerald", "navy"]
            }

            tweaks = re.split(r",| and | with ", user_message, flags=re.IGNORECASE)

            for tweak in tweaks:
                tweak = tweak.strip()
                if not tweak:
                    continue

                action = "add"
                if "remove" in tweak.lower():
                    action = "remove"
                elif "change" in tweak.lower():
                    action = "change"

                field, matched_kw = detect_field_from_text(tweak, keyword_map)

                if field:
                    # Colors list handling
                    if field == "colors_list":
                        current_colors = set(session.get("colors_list", []))
                        if isinstance(current_colors, str):
                            current_colors = {current_colors}

                        if action == "add":
                            current_colors.add(matched_kw)
                        elif action == "remove":
                            current_colors.discard(matched_kw)
                        elif action == "change":
                            colors_in_text = [c for c in keyword_map["colors_list"] if c in tweak.lower()]
                            if len(colors_in_text) == 2:
                                old_color, new_color = colors_in_text
                                if old_color in current_colors:
                                    current_colors.discard(old_color)
                                current_colors.add(new_color)

                        session["colors_list"] = list(current_colors)

                    # Footwear/accessories
                    elif field == "pair_override":
                        current_pair = session.get("pair_override", "")
                        if action == "remove":
                            session["pair_override"] = ""
                        elif action == "change" or action == "add":
                            session["pair_override"] = tweak

                    # Other fields (occasion, theme, skin/hair)
                    else:
                        if action in ["add", "change"]:
                            session[field] = tweak
                        elif action == "remove":
                            session[field] = ""

                else:
                    # Treat as query change
                    if session.get("query"):
                        session["query"] += f", {tweak}"
                    else:
                        session["query"] = tweak

            if not session.get("query"):
                session["query"] = session.get("recommendation", {}).get("item", "")

            recommendation = recommend_outfit(
                query=session["query"],
                occasion=session.get("occasion", ""),
                theme=session.get("theme", ""),
                skin_color=session.get("skin_color", ""),
                hair_color=session.get("hair_color", ""),
                hair_style=session.get("hair_style", ""),
                pair_override=session.get("pair_override", None),
            )

            session["recommendation"] = recommendation
            session["step"] = 10
            chat_sessions[session_id] = session

            return JsonResponse({
                "done": True,
                "reply": "Here’s your updated outfit recommendation!",
                "recommendations": recommendation,
                "follow_up": "Do you want to tweak anything else?"
            })

        elif step == 10:  # After a tweak
            if user_message in ["yes", "y", "yeah", "yep"]:
                session["step"] = 9
                chat_sessions[session_id] = session
                return JsonResponse({"reply": "Alright! What would you like to change this time?"})
            else:
                session["step"] = 0
                chat_sessions[session_id] = session
                return JsonResponse({"reply": "Perfect! Your outfit recommendation is finalized. Let's start fresh — what’s your main outfit piece?"})




    return JsonResponse({"error": "Invalid request"}, status=400)

def detect_field_from_text(text, keyword_map):
    """Return (field, matched_keyword) if a match is found in text."""
    text_lower = text.lower()
    for field, keywords in keyword_map.items():
        for kw in keywords:
            if kw in text_lower or get_close_matches(kw, text_lower.split(), n=1, cutoff=0.8):
                return field, kw
    return None, None

def recommend_outfit(
    query,
    occasion="",
    theme="",
    skin_color="",
    hair_color="",
    hair_style="",
    pair_override=None,
    base_recommendation=None
):
    """
    Calls OpenAI to get a fashion recommendation with Pinterest images + Mystic-generated image.
    Respects pair_override if provided.
    """
    # If we have a base recommendation, clone and adjust instead of starting fresh
    if base_recommendation:
        recommendation = base_recommendation.copy()

        if pair_override:
            recommendation["pair_with"] = pair_override
        return recommendation
    # Step 1: Get AI recommendation
    prompt = (
        f"You are a fashion assistant. Respond ONLY in valid JSON with the keys: "
        f"'item' (string), 'pair_with' (array of at least one item to pair with), "
        f"'colors' (array of at least one color). "
        f"The given input is {query}. "
        f"Full-body portrait of a person dressed in a fashionable outfit suitable for {occasion or 'any occasion'}. "
        f"The theme is {theme or 'neutral'}. "
        f"The person has {skin_color or 'unspecified skin tone'} skin, "
        f"{hair_color or 'unspecified hair color'} hair styled in {hair_style or 'an unspecified hairstyle'}. "
        f"The outfit colors should complement the person's skin tone and hair color."
    )

    chat_response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a fashion assistant. Respond ONLY in valid JSON with these keys: "
                    "'item' (string), 'pair_with' (array), 'colors' (array). "
                    "If unsure, guess appropriate values so they are never empty."
                )
            },
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    try:
        rec = json.loads(chat_response.choices[0].message.content.strip())
    except json.JSONDecodeError:
        rec = {"item": query, "pair_with": [], "colors": []}

    # Step 2: Apply pair_override if user specified
    if pair_override:
        rec["pair_with"] = [pair_override]

    # Step 3: Ensure defaults
    rec["item"] = rec.get("item", query)
    if not rec.get("pair_with"):
        rec["pair_with"] = ["matching accessories"]
    if not rec.get("colors"):
        rec["colors"] = ["black"]

    pair_with_list = rec["pair_with"]
    colors_list = rec["colors"]

    # Step 4: Build Pinterest search
    search_term_parts = [
        rec["item"],
        occasion,
        theme,
        *pair_with_list,
        *colors_list,
        skin_color,
        hair_color,
        hair_style
    ]
    search_term = " ".join([part for part in search_term_parts if part])
    pinterest_data = get_pinterest_images(search_term)

    rec["image_examples"] = pinterest_data["images"]
    rec["pinterest_search_url"] = pinterest_data["search_url"]

    # Step 5: Create Mystic prompt (always uses final rec values)
    mystic_prompt = (
        f"Full-body, head-to-toe fashion photo showing the complete outfit including footwear, "
        f"person wearing {rec['item']}, "
        f"paired with {', '.join(pair_with_list)}, "
        f"in {', '.join(colors_list)} colors. "
        f"Occasion: {occasion or 'any'}, Theme: {theme or 'any'}. "
        f"Skin tone: {skin_color or 'unspecified'}, Hair: {hair_color or 'unspecified'} {hair_style or ''}. "
        "High-resolution, photorealistic."
    )


    mystic_image = generate_mystic_image_base64(mystic_prompt)
    if mystic_image:
        rec["image_examples"].append(mystic_image)

    return rec



def extract_keywords(description):
    """
    Extract main clothing items and colors from a GPT-generated description.
    """
    # Get just 'Black faux fur jacket', 'White crop top', etc.
    matches = re.findall(r'\b(?:Black|White|Red|Blue|Green|Beige|Pink|Brown|Grey|Gray|Yellow|Orange)\b.*?(?=[.,]|$)', description, re.IGNORECASE)
    
    # If nothing found, fall back to first sentence's nouns
    if not matches:
        matches = description.split(".")[0].split(",")[:3]
    
    # Clean up whitespace and join
    return ", ".join([m.strip() for m in matches])



def generate_mystic_image_base64(prompt):
    """
    Generate outfit image using Freepik Mystic API, wait until ready, return as base64 string.
    """
    try:
        # 1️⃣ Create generation task
        create_url = "https://api.freepik.com/v1/ai/mystic"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-freepik-api-key": FREEPIK_API_KEY
        }
        payload = {
            "prompt": prompt,
            "resolution": "1k",
            "aspect_ratio": "widescreen_16_9"
        }

        res = requests.post(create_url, json=payload, headers=headers, timeout=30)
        res.raise_for_status()
        create_resp = res.json()

        task_id = create_resp.get("data", {}).get("task_id")
        if not task_id:
            print("❌ Mystic API: No task_id returned.")
            return None

        # 2️⃣ Poll for completion
        status_url = f"https://api.freepik.com/v1/ai/mystic/{task_id}"
        while True:
            poll = requests.get(status_url, headers={"x-freepik-api-key": FREEPIK_API_KEY}, timeout=15)
            poll.raise_for_status()
            status_resp = poll.json()

            data = status_resp.get("data", {})
            status = data.get("status")

            if status == "COMPLETED":
                generated_list = data.get("generated", [])
                if generated_list and isinstance(generated_list, list):
                    image_url = generated_list[0]  # ✅ Now it's a plain string
                    if image_url:
                        img_resp = requests.get(image_url, timeout=15)
                        img_resp.raise_for_status()
                        return f"data:image/jpeg;base64,{base64.b64encode(img_resp.content).decode('utf-8')}"
                return None

            elif status in ["FAILED", "CANCELLED"]:
                print(f"❌ Mystic API: Generation failed - {status}")
                return None

            time.sleep(2)

    except Exception as e:
        print(f"❌ Freepik Mystic API error: {e}")
        return None

def extract_clothing_description(image_file):

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"),organization=os.getenv("OPENAI_ORGANIZATION"))

    image_b64 = base64.b64encode(image_file.read()).decode("utf-8")
    prompt = "Describe the clothing items in this image."

    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{image_b64}"
                    }
                }
            ]
        }]
    )
    return res.choices[0].message.content.strip()













def get_pinterest_images(search_term, limit=5):
    query = urllib.parse.quote(search_term)
    url = f"https://www.pinterest.com/search/pins/?q={query}"
    response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
    soup = BeautifulSoup(response.text, "html.parser")

    images = []
    for img in soup.find_all("img", src=True):
        if "236x" in img["src"]:  # small preview size
            images.append(img["src"])
        if len(images) >= limit:
            break

    return {
        "images": images,
        "search_url": url
    }




