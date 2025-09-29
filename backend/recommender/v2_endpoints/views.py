from copy import deepcopy
from rest_framework.decorators import api_view, parser_classes
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
import json
from ..services.chat_v2 import generate_reply, generate_reply_for_image

@api_view(["POST"])
def chat_recommend_v2(request):
    message = request.data.get("message")
    image = request.data.get("image")

    if image and message:
        replies = generate_reply_for_image()
    else:
        replies = generate_reply(message)
    
    return Response({
            "reply": replies[0],
            "basic_idea": replies[1],
            "recommendation":{
                "image_examples":[replies[2]],
                "item": "",
            "pair_with":[],
            "colors": [],
            "notes": ""
            }
    })