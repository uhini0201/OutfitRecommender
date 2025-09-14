from copy import deepcopy
from rest_framework.decorators import api_view, parser_classes
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .serializers import ChatRequestSerializer
import json
from .services import chat, image, outfit
from .response_schema import format_recommendation_response


@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def chat_recommend(request):
    serializer = ChatRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    if not request.session.session_key:
        request.session.create()

    user_message = serializer.validated_data.get("message", "")
    user_lower = user_message.strip().lower()
    image_file = serializer.validated_data.get("image")

    # ---- Conversation state ----
    conversation = deepcopy(request.session.get("chat_history", []))
    details = deepcopy(request.session.get("user_details")) if request.session.get("user_details") else {
        "query": None,
        "occasion": None,
        "theme": None,
        "colors_list": []
    }

    # ---- If user responds after recommendation ----
    if request.session.get("recommendation_given") and not request.session.get("tweak_mode"):
        rec = request.session.get("last_recommendation")

        # 👉 User asks for images
        if any(word in user_lower for word in ["image", "images", "pinterest", "show me", "show images"]) or any(word in user_lower for word in ["no", "done", "that's all", "thanks", "this is good", "perfect"]):
            
             # 🔹 Force a final full recommendation (with footwear, accessories, hairstyle)
            rec = outfit.recommend_outfit(**details)
            response_data = format_recommendation_response(details, rec, include_images=True)


            # Add a fresh follow-up message
            response_data["follow_up"] = "Got it! Hope we could help you! 👋 How can I help you with your outfit today?"

            # 🔹 Reset session after sending final response
            request.session.flush()
            request.session.create()
            return Response(response_data)

        # 👉 User asks for tweaks
        if any(word in user_lower for word in ["yes", "sure", "ok", "yep", "yeah","tweak", "change", "adjust", "different"]):
            request.session["tweak_mode"] = True
            return Response({"reply": "Sure! Tell me what you’d like to tweak — colors, vibe, or formality?"})

        # # 👉 User ends
        # if any(word in user_lower for word in ["no", "done", "that's all", "thanks"]):
        #     request.session.flush()
        #     request.session.create()
        #     return Response({"reply": "Got it! Hope we could help you! 👋 How can I help you with your outfit today?"})

    # ---- If user tweaks recommendation ----
    if request.session.get("tweak_mode") and request.session.get("last_recommendation"):
        rec = request.session["last_recommendation"]

        tweak_prompt = f"""
        You are a fashion stylist. Current recommendation:
        {json.dumps(rec, indent=2)}

        User says: "{user_message}"

        Update the outfit JSON (item, pair_with, colors, notes, footwear, accessories, hairstyle) as needed.
        Only return valid JSON.
        """
        try:
            ai_resp = chat.client.chat.completions.create(
                model="gpt-4-turbo",
                messages=[{"role": "system", "content": tweak_prompt}],
                response_format={"type": "json_object"}
            )
            updated_rec = json.loads(ai_resp.choices[0].message.content)
            updated_rec = outfit.addedTweak_Recommend_Outfit(updated_rec)
            request.session["last_recommendation"] = updated_rec

            follow_up = "Would you like me to show example images and Pinterest inspirations for this updated look?"
            return Response(format_recommendation_response(details, updated_rec, follow_up=follow_up))
        except Exception as e:
            print("Tweak GPT failed:", e)
            return Response({"reply": "Sorry, I couldn’t apply that tweak. Could you try again?"})

    # ---- If image uploaded ----
    parsed_image = {}
    if image_file:
        desc = image.extract_clothing_description(image_file)
        parsed_image = image.extract_keywords(desc)
        for k, v in parsed_image.items():
            if v and not details.get(k):
                details[k] = v
        conversation.append({"role": "user", "content": f"[Uploaded image: {desc}]"})

    # ---- Add text input ----
    if user_message.strip():
        conversation.append({"role": "user", "content": user_message})
        if not details.get("query"):
            details["query"] = user_message.strip()
        if not details.get("colors_list"):
            extracted_colors = image.extract_keywords(user_message).get("colors_list", [])
            if extracted_colors:
                details["colors_list"] = extracted_colors

    request.session["user_details"] = details

    # ---- Continue chat ----
    msg = chat.continue_chat(conversation, parsed_image=parsed_image, current_info=details)
    reply_text = msg.content
    basic_idea = None

    # ---- Strip JSON block if present ----
    if "[JSON]" in reply_text and "[/JSON]" in reply_text:
        natural_reply = reply_text.split("[JSON]")[0].strip()
        json_part = reply_text.split("[JSON]")[1].split("[/JSON]")[0].strip()

        try:
            new_details = json.loads(json_part)
            if "basic_idea" in new_details:
                basic_idea = new_details["basic_idea"]
                new_details.pop("basic_idea", None)

            for k, v in new_details.items():
                if k == "query":
                    if not details.get(k):
                        details[k] = v
                    elif v and len(v.strip()) > len(details[k].strip()):
                        details[k] = v
                else:
                    if v not in [None, "", [], "❓", "unknown", "null", "unspecified"]:
                        details[k] = v

            request.session["user_details"] = details
        except Exception as e:
            print("Failed to parse GPT details JSON:", e)

        reply_text = natural_reply

    # ---- Save conversation ----
    conversation.append({"role": "assistant", "content": reply_text})
    request.session["chat_history"] = conversation
    request.session["user_details"] = details
    request.session.modified = True

    # ---- Generate recommendation ----
    required_fields = ["query", "occasion", "theme"]
    if all(details.get(field) for field in required_fields) and details.get("colors_list"):
        rec = outfit.recommend_outfit(**details)
        request.session["recommendation_given"] = True
        request.session["last_recommendation"] = rec
        request.session["tweak_mode"] = False

        follow_up = "Would you like me to tweak this look?" 
        return Response(format_recommendation_response(details, rec, basic_idea=basic_idea, follow_up=follow_up,include_images=True))

    return Response({"reply": reply_text, "basic_idea": basic_idea})


@api_view(["POST"])
def reset_session(request):
    request.session.flush()
    return Response({"status": "session reset"})
