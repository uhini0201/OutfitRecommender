def format_recommendation_response(details, rec, include_images=False, follow_up=None,basic_idea=None):
    """
    Formats a structured response for the frontend.
    """
    # Natural structured recommendation
    structured_recommendation = (
        f"For your {details.get('occasion')} with a {details.get('theme')} vibe, "
        f"I suggest starting with {rec['item']}. "
        f"Pair it with {', '.join(rec['pair_with'])} to complement the look. "
        f"The chosen palette of {', '.join(rec['colors'])} ties everything together beautifully. "
        f"{rec['notes']}"
    )

    # Base response
    response = {
        "reply": structured_recommendation,
        "recommendation": {
            "item": rec.get("item"),
            "pair_with": rec.get("pair_with", []),
            "colors": rec.get("colors", []),
            "notes": rec.get("notes", ""),
        },
        "follow_up": follow_up or "Would you like me to show example images and Pinterest ideas?",
        "basic_idea": basic_idea
    }

    # Add images + Pinterest only if include_images=True
    if include_images:
        if rec.get("image_examples"):
            response["recommendation"]["image_examples"] = rec["image_examples"]
        if rec.get("pinterest_search_url"):
            response["recommendation"]["pinterest_search_url"] = rec["pinterest_search_url"]

    return response
