tools = [
    {
        "type": "function",
        "name": "generate_mystic_image_base64",
        "description": "Generate image from the prompt if it describes any fashion suggestions.",
        "parameters": {
              "type": "object",
              "properties": {
                  "prompt": {
                      "type": "string",
                      "description": "Fashion dress suggestions prompt"
                  }
              },
              "required": ["prompt"]
          }
    }
]