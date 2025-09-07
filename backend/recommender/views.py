from copy import deepcopy
from rest_framework.decorators import api_view, parser_classes
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .serializers import ChatRequestSerializer
import json
from .services import chat, image, outfit

@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def chat_recommend(request):
    serializer = ChatRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    

    # Ensure session exists
    if not request.session.session_key:
        request.session.create()


    user_message = serializer.validated_data.get("message", "")
    user_lower = user_message.strip().lower()
    image_file = serializer.validated_data.get("image")

    # If we just gave a recommendation, check user's reply
    # if request.session.get("recommendation_given"):
    #     user_lower = user_message.strip().lower()

    #     if any(word in user_lower for word in ["no", "nope", "that's all", "thanks", "thank you", "nah"]):
    #         goodbye = "Hope we could help you! 👋 How can I help you with your outfit today?"
    #         request.session.flush()
    #         request.session.create()
    #         return Response({"reply": goodbye})

    #     elif any(word in user_lower for word in ["yes", "sure", "ok", "yep", "yeah"]):
    #         request.session["tweak_mode"] = True
    #         return Response({"reply": "Sure! What tweaks would you like to make?"})


    #     # If it's not a clear yes/no, just continue as normal
    #     request.session.pop("recommendation_given", None)
    
    # ---- Load conversation & details ----
    conversation = deepcopy(request.session.get("chat_history", []))
    details = deepcopy(request.session.get("user_details")) if request.session.get("user_details") else {
        "query": None,
        "occasion": None,
        "theme": None,
        "gender": None,
        "body_type": None,
        "skin_color": None,
        "hair_color": None,
        "hair_style": None,
        "colors_list": []
    }

    # Handle tweak mode safely
    if request.session.get("recommendation_given") and not request.session.get("tweak_mode"):
        if any(word in user_lower for word in ["yes", "sure", "ok", "yep", "yeah"]):
            request.session["tweak_mode"] = True
            return Response({"reply": "Sure! What tweaks would you like to make?"})
        if any(word in user_lower for word in ["no", "done", "that's all", "thanks"]):
            request.session["tweak_mode"] = False
            request.session.flush()
            request.session.create()
            return Response({"reply": "Got it! Hope we could help you! 👋 How can I help you with your outfit today?"})
    if request.session.get("tweak_mode") and request.session.get("last_recommendation"):
        rec = request.session["last_recommendation"]
        rec_for_gpt = {
            "item": rec.get("item"),
            "pair_with": rec.get("pair_with"),
            "colors": rec.get("colors"),
            "notes": rec.get("notes")
        }
     
        MAX_USER_MSG_LENGTH = 1000
        user_msg_for_gpt = user_message[:MAX_USER_MSG_LENGTH]


        # GPT-assisted tweak modification
        tweak_prompt = f"""
        You are a fashion stylist. The current outfit recommendation is:
        {json.dumps(rec_for_gpt, indent=2)}

        The user says: "{user_msg_for_gpt}"

        Modify ONLY the fields needed (item, pair_with, colors, notes) to reflect the tweak request.
        Keep all other parts unchanged unless explicitly instructed.
        Return ONLY valid JSON in the same format as the input.
        """
        try:
            ai_resp = chat.client.chat.completions.create(
                model="gpt-4-turbo",
                messages=[{"role": "system", "content": tweak_prompt}],
                response_format={"type": "json_object"}
            )
            updated_rec = json.loads(ai_resp.choices[0].message.content)
            print(tweak_prompt)
            print(updated_rec)

            updated_rec=outfit.addedTweak_Recommend_Outfit(rec)
            request.session["last_recommendation"] = updated_rec
            # updated_rec={
            #     "image_examples": rec.get("image_examples", []),  # list of URLs or image IDs
            #     "pinterest_search_url": rec.get("pinterest_search_url")
            # }
            return Response({
                "reply": "Here's your updated recommendation!",
                "recommendation": updated_rec
            })
        except Exception as e:
            print("Tweak GPT failed:", e)
            return Response({"reply": "Sorry, I couldn’t apply that tweak. Could you try again?"})


    # ---- If image uploaded ----
    parsed_image = {}
    if image_file:
        desc = image.extract_clothing_description(image_file)
        parsed_image = image.extract_keywords(desc)
        # Fill details from parsed image if missing
        for k, v in parsed_image.items():
            if v and not details.get(k):
                details[k] = v
        conversation.append({"role": "user", "content": f"[Uploaded image: {desc}]"})

    # ---- Add text input to conversation ----
    if user_message.strip():
        conversation.append({"role": "user", "content": user_message})

        # ✅ Pre-fill query if missing
        if not details.get("query"):
            details["query"] = user_message.strip()

        # ✅ Optionally detect colors from the text if colors_list is empty
        if not details.get("colors_list"):
            extracted_colors = image.extract_keywords(user_message).get("colors_list", [])
            if extracted_colors:
                details["colors_list"] = extracted_colors


    # ---- Save current details ----
    request.session["user_details"] = details

    # ---- Ask GPT ----
    msg = chat.continue_chat(
        conversation,
        parsed_image=parsed_image,
        current_info=details
    )

    # ---- Extract structured details from GPT reply ----
    reply_text = msg.content
    if "[JSON]" in reply_text and "[/JSON]" in reply_text:
        natural_reply = reply_text.split("[JSON]")[0].strip()
        json_part = reply_text.split("[JSON]")[1].split("[/JSON]")[0].strip()
        try:
            new_details = json.loads(json_part)

            # Merge new details into existing ones without losing old values
            for k, v in new_details.items():
                if k == "query":
                    # Keep the longest, most descriptive query
                    if not details.get(k):
                        details[k] = v
                    elif v and len(v.strip()) > len(details[k].strip()):
                        details[k] = v
                else:
                    # For all other fields, update only if value is meaningful and not empty
                    if v not in [None, "", [], "❓", "unknown", "null", "unspecified"]:
                        details[k] = v

            # ---- AI Backfill for missing fields ----
            missing_fields = [k for k, v in details.items() if not v]
            if missing_fields:
                conversation_text = "\n".join(
                    f"{msg['role']}: {msg['content']}" for msg in conversation
                )
                ai_fill_prompt = f"""
    You are a fashion assistant. Based on the conversation below, fill in ONLY the missing fields from:
    {missing_fields}

    Conversation so far:
    {conversation_text}

    Return a JSON object with keys exactly matching the missing fields. 
    If you cannot determine a field, set its value to null.
    """
                try:
                    ai_resp = chat.client.chat.completions.create(
                        model="gpt-3.5-turbo",
                        messages=[{"role": "system", "content": ai_fill_prompt}],
                        response_format={"type": "json_object"}  # ✅ Force valid JSON output
                    )

                    ai_json = json.loads(ai_resp.choices[0].message.content)
                    for k, v in ai_json.items():
                        if v not in [None, "", [], "❓", "unknown", "null", "unspecified"]:
                            details[k] = v
                except Exception as e:
                    print("AI backfill failed:", e)

            # Save merged details
            request.session["user_details"] = details
            reply_text = natural_reply

            # Debug print in backend only
            print("\n[DEBUG] Current gathered details after merge & backfill:")
            for field, value in details.items():
                print(f"  {field}: {value if value else '❓'}")
            print("-" * 50)

        except Exception as e:
            print("Failed to parse GPT details JSON:", e)
            reply_text = natural_reply


    # ---- Save conversation ----
    conversation.append({"role": "assistant", "content": reply_text})
    request.session["chat_history"] = conversation
    request.session["user_details"] = details
    request.session.modified = True

    # ---- Show gathered details ----
    # details_display = "\n\n**Current gathered details:**\n"
    # for k, v in details.items():
    #     details_display += f"- **{k}**: {v if v else '❓'}\n"

    # reply_text += details_display
    rec = None  # ✅ define default
    follow_up = None

    # ---- Check if we should recommend outfit ----
    required_fields = ["query", "occasion", "theme", "gender", "body_type", "skin_color", "hair_color", "hair_style"]
    if all(details.get(field) for field in required_fields) and details.get("colors_list"):
        rec = outfit.recommend_outfit(**details)
        request.session["recommendation_given"] = True
        request.session["last_recommendation"] = rec
        request.session["tweak_mode"] = False
        reply_text += "\n\n**Here's your outfit recommendation:**\n"
        reply_text += f"**Main Item:** {rec['item']}\n"
        reply_text += f"**Pair With:** {', '.join(rec['pair_with'])}\n"
        reply_text += f"**Colors:** {', '.join(rec['colors'])}\n"
        reply_text += f"**Notes:** {rec['notes']}\n"

        if rec.get("pinterest_search_url"):
            reply_text += f"[See more ideas on Pinterest]({rec['pinterest_search_url']})\n"
        follow_up = "Would you like any tweaks to this recommendation?"
    return Response({"reply": reply_text,"recommendation": rec,"follow_up": follow_up})

@api_view(["POST"])
def reset_session(request):
    request.session.flush()
    return Response({"status": "session reset"})

