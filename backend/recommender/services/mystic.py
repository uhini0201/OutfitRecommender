import os
import json
from openai import OpenAI
import requests
import re
import time
import base64
from bs4 import BeautifulSoup
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from dotenv import load_dotenv


# Load environment variables from .env
load_dotenv()


FREEPIK_API_KEY = os.getenv("FREEPIK_API_KEY")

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