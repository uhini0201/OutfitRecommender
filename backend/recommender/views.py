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

    user_message = serializer.validated_data.get("message", "")
    image_file = serializer.validated_data.get("image")

    parsed_image = {}
    if image_file:
        desc = image.extract_clothing_description(image_file)
        parsed_image = image.extract_keywords(desc)

    # ---- Load or init conversation ----
    conversation = request.session.get("chat_history", [])

    # ---- Add user message ----
    conversation.append({"role": "user", "content": user_message})

    # ---- Ask GPT ----
    msg = chat.continue_chat(conversation, parsed_image=parsed_image)

    # ---- Handle tool calls ----
    if msg.tool_calls:
        for tool in msg.tool_calls:
            if tool.function.name == "recommend_outfit":
                args = json.loads(tool.function.arguments)
                rec = outfit.recommend_outfit(**args)
                conversation.append({"role": "assistant", "content": rec})

                request.session["chat_history"] = conversation
                request.session.modified = True
                request.session.save()
                return Response({"reply": rec})

    # ---- Normal assistant reply ----
    conversation.append({"role": "assistant", "content": msg.content})

    # ---- Save back into session ----
    request.session["chat_history"] = conversation
    request.session.modified = True
    request.session.save()

    return Response({"reply": msg.content})
