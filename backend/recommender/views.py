import os
import io
import json
from openai import OpenAI
import base64
import urllib.parse
import requests
import re
import time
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
        user_message = request.POST.get("message", "").strip()

        # Get or create session
        session = chat_sessions.get(session_id, {
            "query": "",
            "occasion": "",
            "theme": "",
            "vibe": "",
            "skin_color": "",
            "hair_color": "",
            "hair_style": "",
            "step": 0
        })

        step = session["step"]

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
            session["step"] += 1
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "Cool. What's the vibe you're going for?"})

        elif step == 3:
            session["vibe"] = user_message
            session["step"] += 1
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "Got it. What’s your skin color?"})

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
            session["step"] += 1
            chat_sessions[session_id] = session
            return JsonResponse({"reply": "And finally, do you have any image to use as reference?"})
        
        elif step == 7:
            user_answer = user_message.lower()

            if user_answer in ["yes", "y", "yeah", "yep"]:
                # User said yes but didn't upload image yet
                image_file = request.FILES.get("image")
                if image_file:
                    # Got image, move to step 8 to process
                    session["step"] += 1
                    chat_sessions[session_id] = session

                    image_description = extract_clothing_description(image_file)
                    keywords = extract_keywords(image_description)
                    query = f"{session['query']}, {keywords}"
                else:
                    # Waiting for image upload
                    chat_sessions[session_id] = session
                    return JsonResponse({"reply": "Please upload the image now."})

            else:
                # User said no
                session["step"] += 1  # move to step 8
                chat_sessions[session_id] = session

        # No image case - just generate recommendation
        query = session["query"]

        
        recommendation = recommend_outfit(
            query=query,
            occasion=session["occasion"],
            theme=session["theme"],
            vibe=session["vibe"],
            skin_color=session["skin_color"],
            hair_color=session["hair_color"],
            hair_style=session["hair_style"]
        )

        chat_sessions.pop(session_id, None)  # Reset

        return JsonResponse({
            "done": True,
            "reply": "Here’s your personalized outfit recommendation!",
            "recommendations": recommendation
        })


    return JsonResponse({"error": "Invalid request"}, status=400)


# @csrf_exempt
# def recommend_image_api(request):
#     if request.method == "POST":
#         image_file = request.FILES.get("image")
#         query = request.POST.get("query", "").strip()
#         occasion = request.POST.get("occasion", "").strip()
#         theme = request.POST.get("theme", "").strip()
#         vibe = request.POST.get("vibe", "").strip()

#         # If image provided, extract description
#         if image_file:
#             image_description = extract_clothing_description(image_file)
#             keywords = extract_keywords(image_description)
            
#             if query:
#                 # Merge user query + AI vision description
#                 query = f"{query}, {keywords}"
#             else:
#                 query = keywords
#         if not query:
#             return JsonResponse({"error": "No query or image provided."}, status=400)

#         try:
#             # Call the same outfit logic used by recommend_api
#             ai_result = recommend_outfit(query, occasion, theme, vibe)

#             response_data = {
#                 "query": query,
#                 "occasion": occasion,
#                 "theme": theme,
#                 "vibe": vibe,
#                 **ai_result
#             }

#             return JsonResponse({"recommendations": [response_data]})
#         except Exception as e:
#             return JsonResponse({
#                 "recommendations": [{
#                     "query": query,
#                     "occasion": occasion,
#                     "theme": theme,
#                     "vibe": vibe,
#                     "item": "",
#                     "pair_with": [],
#                     "colors": [],
#                     "image_examples": [],
#                     "error": str(e)
#                 }]
#             }, status=500)


# @csrf_exempt
# def recommend_image_api(request):
#     if request.method == "POST":
#         image_file = request.FILES.get("image")
#         query = request.POST.get("query", "").strip()
#         occasion = request.POST.get("occasion", "").strip()
#         theme = request.POST.get("theme", "").strip()
#         vibe = request.POST.get("vibe", "").strip()

#         # Step 1: If image provided, extract description & keywords
#         if image_file:
#             image_description = extract_clothing_description(image_file)
#             keywords = extract_keywords(image_description)

#             if query:
#                 query = f"{query}, {keywords}"
#             else:
#                 query = keywords

#         if not query:
#             return JsonResponse({"error": "No query or image provided."}, status=400)

#         try:
#             # Step 2: AI outfit recommendation (existing logic)
#             ai_result = recommend_outfit(query, occasion, theme, vibe)

#             # Step 3: Build Mystic prompt
#             prompt_parts = [
#                 f"High-quality fashion photo of {ai_result.get('item', query)}",
#                 f"Pair with: {', '.join(ai_result.get('pair_with', []))}" if ai_result.get('pair_with') else "",
#                 f"Colors: {', '.join(ai_result.get('colors', []))}" if ai_result.get('colors') else "",
#                 f"Occasion: {occasion}" if occasion else "",
#                 f"Theme: {theme}" if theme else "",
#                 f"Vibe: {vibe}" if vibe else ""
#             ]
#             mystic_prompt = ", ".join([p for p in prompt_parts if p])

#             # Step 4: Call Mystic image generation
#             mystic_image = generate_mystic_image_base64(mystic_prompt)

#             # Step 5: Build final response
#             response_data = {
#                 "query": query,
#                 "occasion": occasion,
#                 "theme": theme,
#                 "vibe": vibe,
#                 "mystic_image": mystic_image,  # ✅ base64 image for frontend
#                 **ai_result
#             }

#             return JsonResponse({"recommendations": [response_data]})
        
#         except Exception as e:
#             return JsonResponse({
#                 "recommendations": [{
#                     "query": query,
#                     "occasion": occasion,
#                     "theme": theme,
#                     "vibe": vibe,
#                     "item": "",
#                     "pair_with": [],
#                     "colors": [],
#                     "image_examples": [],
#                     "mystic_image": None,
#                     "error": str(e)
#                 }]
#             }, status=500)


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



# @csrf_exempt
# def recommend_api(request):
#     if request.method == "GET":
#         query = request.GET.get("query", "")
#         occasion = request.GET.get("occasion", "")
#         theme = request.GET.get("theme", "")
#         vibe = request.GET.get("vibe", "")

#         if not query:
#             return JsonResponse({"error": "Query is required."}, status=400)

#         try:
#             ai_result = recommend_outfit(query, occasion, theme, vibe)

#             # Merge user input with AI output
#             response_data = {
#                 "query": query,
#                 "occasion": occasion,
#                 "theme": theme,
#                 "vibe": vibe,
#                 **ai_result  # merges the item, pair_with, colors, image_examples
#             }

#             # Always return as a list of recommendations
#             return JsonResponse({"recommendations": [response_data]})

#         except Exception as e:
#             return JsonResponse({
#                 "recommendations": [{
#                     "query": query,
#                     "occasion": occasion,
#                     "theme": theme,
#                     "vibe": vibe,
#                     "item": "",
#                     "pair_with": [],
#                     "colors": [],
#                     "image_examples": [],
#                     "error": str(e)
#                 }]
#             }, status=500)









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

# def recommend_outfit(query, occasion="", theme="", vibe=""):
#     """
#     Calls OpenAI to get a fashion recommendation with real Pinterest images + Mystic-generated image.
#     """
#     # Step 1: Get AI recommendation
#     prompt = (
#         f"Suggest a fashionable outfit for '{query}'. "
#         f"Occasion: {occasion or 'any'}, Theme: {theme or 'any'}, Vibe: {vibe or 'any'}. "
#         "Return ONLY valid JSON with keys: item (string), pair_with (list), colors (list)."
#     )
#     chat_response = client.chat.completions.create(
#         model="gpt-3.5-turbo",
#         messages=[
#             {"role": "system", "content": "You are a fashion assistant. Respond ONLY in valid JSON."},
#             {"role": "user", "content": prompt}
#         ],
#         response_format={"type": "json_object"},
#         temperature=0.7,
#     )

#     try:
#         rec = json.loads(chat_response.choices[0].message.content.strip())
#     except json.JSONDecodeError:
#         rec = {"item": query, "pair_with": [], "colors": []}

#     # Step 2: Ensure keys exist
#     pair_with_list = rec.get("pair_with", [])
#     colors_list = rec.get("colors", [])

#     # Step 3: Build Pinterest search term from all data
#     search_term_parts = [rec.get("item", query)] + pair_with_list + colors_list
#     search_term = " ".join(search_term_parts)
#     pinterest_data = get_pinterest_images(search_term)

#     # Step 4: Set Pinterest results
#     rec["image_examples"] = pinterest_data["images"]
#     rec["pinterest_search_url"] = pinterest_data["search_url"]

#     # Step 5: Create Mystic prompt from AI output
#     mystic_prompt = (
#         f"Main item: {rec.get('item', query)}. "
#         f"Pair with: {', '.join(pair_with_list) if pair_with_list else 'none'}. "
#         f"Colors: {', '.join(colors_list) if colors_list else 'any'}. "
#         f"Occasion: {occasion or 'any'}. "
#         f"Theme: {theme or 'any'}. "
#         f"Vibe: {vibe or 'any'}. "
#         "Photorealistic high-quality fashion photograph."
#     )

#     # Step 6: Add Mystic image
#     mystic_image = generate_mystic_image_base64(mystic_prompt)
#     if mystic_image:
#         rec["image_examples"].append(mystic_image)

#     return rec

def recommend_outfit(query, occasion="", theme="", vibe="", skin_color="", hair_color="", hair_style=""):
    """
    Calls OpenAI to get a fashion recommendation with Pinterest images + Mystic-generated image.
    Now includes personal appearance details in prompt.
    """
    # Step 1: Get AI recommendation
    prompt = (
        f"You are a fashion assistant. Respond ONLY in valid JSON with the keys: "
        f"The given input is {query} (string), 'pair_with' (array of at least one item to pair with), "
        f"'colors' (array of at least one color). "
        f"A full-body portrait of a person dressed in a fashionable outfit suitable for {occasion or 'any occasion'}. "
        f"The theme is {theme or 'neutral'}, with a {vibe or 'casual'} vibe. "
        f"The person has {skin_color or 'unspecified skin tone'} skin, "
        f"{hair_color or 'unspecified hair color'} hair styled in {hair_style or 'an unspecified hairstyle'}. "
        f"The outfit colors should complement the person's skin tone and hair color."
    )

    print("in here")

    chat_response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a fashion assistant. Respond ONLY in valid JSON with these keys: "
                    "'query' (string), 'pair_with' (array of at least one item to pair with), "
                    "'colors' (array of at least one color). "
                    "If unsure, guess appropriate values so they are never empty."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    try:
        rec = json.loads(chat_response.choices[0].message.content.strip())
    except json.JSONDecodeError:
        rec = {"item": query, "pair_with": [], "colors": []}

    # Step 2: Ensure keys exist
    pair_with_list = rec.get("pair_with", [])
    colors_list = rec.get("colors", [])

    # Step 3: Build Pinterest search term (including appearance)
    search_term_parts = [
        rec.get("item", query),
        occasion,
        theme,
        vibe,
        *pair_with_list,
        *colors_list,
        skin_color,
        hair_color,
        hair_style
    ]
    search_term = " ".join([part for part in search_term_parts if part])
    pinterest_data = get_pinterest_images(search_term)

    # Step 4: Set Pinterest results
    rec["image_examples"] = pinterest_data["images"]
    rec["pinterest_search_url"] = pinterest_data["search_url"]

    # Step 5: Create Mystic prompt
    # mystic_prompt = (
    #     f"Main item: {rec.get('item', query)}. "
    #     f"Pair with: {', '.join(pair_with_list) if pair_with_list else 'none'}. "
    #     f"Colors: {', '.join(colors_list) if colors_list else 'any'}. "
    #     f"Occasion: {occasion or 'any'}. "
    #     f"Theme: {theme or 'any'}. "
    #     f"Vibe: {vibe or 'any'}. "
    #     f"Skin color: {skin_color or 'unspecified'}. "
    #     f"Hair color: {hair_color or 'unspecified'}, Hair style: {hair_style or 'unspecified'}. "
    #     "Photorealistic high-quality fashion photograph."
    # )
    mystic_prompt = (
        f"Full-body fashion photo of a person wearing {rec.get('item', query)}, "
        f"paired with {', '.join(pair_with_list) or 'matching pieces'}, "
        f"in {', '.join(colors_list) or 'any colors'}. "
        f"Occasion: {occasion or 'any'}, Theme: {theme or 'any'}, Vibe: {vibe or 'any'}. "
        f"Skin: {skin_color or 'unspecified'}, Hair: {hair_color or 'unspecified'} {hair_style or ''}. "
        "Photorealistic."
    )


    # Step 6: Add Mystic image
    mystic_image = generate_mystic_image_base64(mystic_prompt)
    if mystic_image:
        rec["image_examples"].append(mystic_image)
    # ✅ Guarantee required keys exist for frontend
    rec["item"] = rec.get("item", query)
    rec["pair_with"] = rec.get("pair_with", [])
    rec["colors"] = rec.get("colors", [])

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


# def parse_image_description(description):
#     categories = {
#         "top": ["shirt", "blouse", "t-shirt", "tank top", "crop top", "sweater", "hoodie"],
#         "outerwear": ["jacket", "coat", "blazer", "cardigan", "fur", "parka"],
#         "bottoms": ["trousers", "pants", "jeans", "shorts", "skirt", "leggings", "dress"],
#         "shoes": ["heels", "boots", "sneakers", "sandals", "loafers", "flats"],
#         "accessories": ["hat", "scarf", "belt", "watch", "necklace", "earrings", "bag", "glasses"]
#     }

#     detected = {k: None for k in categories.keys()}
#     desc_lower = description.lower()

#     for cat, keywords in categories.items():
#         for kw in keywords:
#             if kw in desc_lower:
#                 # Naively extract phrase with keyword and a few words before it (for color, adjectives)
#                 pattern = r"([a-z\s]{0,15}" + re.escape(kw) + r"[a-z\s]{0,15})"
#                 match = re.search(pattern, desc_lower)
#                 if match:
#                     # Capitalize first letter for nicer output
#                     detected[cat] = match.group(0).strip().capitalize()
#                     break

#     return detected

# def recommend_outfit_with_prompt(prompt):
#     chat_response = client.chat.completions.create(
#         model="gpt-3.5-turbo",
#         messages=[
#             {"role": "system", "content": "You are a fashion assistant. Respond ONLY in valid JSON."},
#             {"role": "user", "content": prompt}
#         ],
#         response_format={"type": "json_object"},
#         temperature=0.7,
#     )

#     try:
#         rec = json.loads(chat_response.choices[0].message.content.strip())
#     except json.JSONDecodeError:
#         rec = {"item": "", "pair_with": [], "colors": []}

#     # Get images from Pinterest as usual
#     search_term = rec.get("item", "") + " " + " ".join(rec.get("pair_with", []))
#     pinterest_data = get_pinterest_images(search_term)
#     rec["image_examples"] = pinterest_data["images"]
#     rec["pinterest_search_url"] = pinterest_data["search_url"]

#     return rec
