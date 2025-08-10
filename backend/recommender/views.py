import os
import json
from openai import OpenAI
import base64
import urllib.parse
import requests
from bs4 import BeautifulSoup
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Initialize OpenAI client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    organization=os.getenv("OPENAI_ORGANIZATION")  # Store in .env if you have multiple orgs
)

@csrf_exempt
def recommend_image_api(request):
    if request.method == "POST":
        image_file = request.FILES.get("image")
        query = request.POST.get("query", "").strip()
        occasion = request.POST.get("occasion", "").strip()
        theme = request.POST.get("theme", "").strip()
        vibe = request.POST.get("vibe", "").strip()

        # If image provided, extract description
        if image_file:
            image_description = extract_clothing_description(image_file)
            keywords = extract_keywords(image_description)
            if query:
                # Merge user query + AI vision description
                query = f"{query}, {keywords}"
            else:
                query = keywords


        if not query:
            return JsonResponse({"error": "No query or image provided."}, status=400)

        try:
            # Call the same outfit logic used by recommend_api
            ai_result = recommend_outfit(query, occasion, theme, vibe)

            response_data = {
                "query": query,
                "occasion": occasion,
                "theme": theme,
                "vibe": vibe,
                **ai_result
            }

            return JsonResponse({"recommendations": [response_data]})
        except Exception as e:
            return JsonResponse({
                "recommendations": [{
                    "query": query,
                    "occasion": occasion,
                    "theme": theme,
                    "vibe": vibe,
                    "item": "",
                    "pair_with": [],
                    "colors": [],
                    "image_examples": [],
                    "error": str(e)
                }]
            }, status=500)



def extract_clothing_description(image_file):

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    image_b64 = base64.b64encode(image_file.read()).decode("utf-8")
    prompt = "Describe the clothing items, colors, and style in this image so I can recommend matching outfits."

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



@csrf_exempt
def recommend_api(request):
    if request.method == "GET":
        query = request.GET.get("query", "")
        occasion = request.GET.get("occasion", "")
        theme = request.GET.get("theme", "")
        vibe = request.GET.get("vibe", "")

        if not query:
            return JsonResponse({"error": "Query is required."}, status=400)

        try:
            ai_result = recommend_outfit(query, occasion, theme, vibe)

            # Merge user input with AI output
            response_data = {
                "query": query,
                "occasion": occasion,
                "theme": theme,
                "vibe": vibe,
                **ai_result  # merges the item, pair_with, colors, image_examples
            }

            # Always return as a list of recommendations
            return JsonResponse({"recommendations": [response_data]})

        except Exception as e:
            return JsonResponse({
                "recommendations": [{
                    "query": query,
                    "occasion": occasion,
                    "theme": theme,
                    "vibe": vibe,
                    "item": "",
                    "pair_with": [],
                    "colors": [],
                    "image_examples": [],
                    "error": str(e)
                }]
            }, status=500)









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

def recommend_outfit(query, occasion="", theme="", vibe=""):
    """
    Calls OpenAI to get a fashion recommendation with real Pinterest images.
    """
    prompt = (
        f"Suggest a fashionable outfit for '{query}'. "
        f"Occasion: {occasion or 'any'}, Theme: {theme or 'any'}, Vibe: {vibe or 'any'}. "
        "Return ONLY valid JSON with keys: item (string), pair_with (list), colors (list)."
    )
    chat_response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a fashion assistant. Respond ONLY in valid JSON."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    try:
        rec = json.loads(chat_response.choices[0].message.content.strip())
    except json.JSONDecodeError:
        rec = {
            "item": query,
            "pair_with": [],
            "colors": []
        }

    # Ensure keys exist even if missing
    pair_with_list = rec.get("pair_with", [])
    colors_list = rec.get("colors", [])

    # Build Pinterest search term
    search_term = f"{query} " + " ".join(pair_with_list)
    pinterest_data = get_pinterest_images(search_term)

    rec["image_examples"] = pinterest_data["images"]
    rec["pinterest_search_url"] = pinterest_data["search_url"]
    print(rec)
    return rec

import re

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


def parse_image_description(description):
    categories = {
        "top": ["shirt", "blouse", "t-shirt", "tank top", "crop top", "sweater", "hoodie"],
        "outerwear": ["jacket", "coat", "blazer", "cardigan", "fur", "parka"],
        "bottoms": ["trousers", "pants", "jeans", "shorts", "skirt", "leggings", "dress"],
        "shoes": ["heels", "boots", "sneakers", "sandals", "loafers", "flats"],
        "accessories": ["hat", "scarf", "belt", "watch", "necklace", "earrings", "bag", "glasses"]
    }

    detected = {k: None for k in categories.keys()}
    desc_lower = description.lower()

    for cat, keywords in categories.items():
        for kw in keywords:
            if kw in desc_lower:
                # Naively extract phrase with keyword and a few words before it (for color, adjectives)
                pattern = r"([a-z\s]{0,15}" + re.escape(kw) + r"[a-z\s]{0,15})"
                match = re.search(pattern, desc_lower)
                if match:
                    # Capitalize first letter for nicer output
                    detected[cat] = match.group(0).strip().capitalize()
                    break

    return detected

def recommend_outfit_with_prompt(prompt):
    chat_response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a fashion assistant. Respond ONLY in valid JSON."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    try:
        rec = json.loads(chat_response.choices[0].message.content.strip())
    except json.JSONDecodeError:
        rec = {"item": "", "pair_with": [], "colors": []}

    # Get images from Pinterest as usual
    search_term = rec.get("item", "") + " " + " ".join(rec.get("pair_with", []))
    pinterest_data = get_pinterest_images(search_term)
    rec["image_examples"] = pinterest_data["images"]
    rec["pinterest_search_url"] = pinterest_data["search_url"]

    return rec
