from .chat import openai_chat
import json

def generate_reply_for_image(message,image):
    pass

def generate_reply(message):
    messages = [message] #-> We need to add conversation history here, also maintaining the context length
    packed_response = openai_chat(messages)

    response = json.loads(packed_response[0])
    image = packed_response[1]
    return (response["normal_reply"],response["basic_idea"],image)