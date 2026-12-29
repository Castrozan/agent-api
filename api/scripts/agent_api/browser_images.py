SITES = {
    "google": {
        "address": "https://www.google.com/",
        "first": " Press its 'Create images' button; the message box then says 'Describe your idea', and the 'AI Mode' "
        "button beside it sends.",
        "seconds": 10,
        "finished": "The reply holds an image whose alternative text is 'AI generated image'.",
    },
    "gemini": {
        "address": "https://gemini.google.com/app",
        "seconds": 20,
        "finished": "The reply says the image is ready and the page holds an image about 1024 pixels wide. The send "
        "button appears once the box has text; do not confuse it with the button that adds files.",
    },
    "chatgpt": {
        "address": "https://chatgpt.com/",
        "seconds": 60,
        "finished": "The page holds an image whose alternative text starts with 'Generated image'. If two are "
        "offered, take one and leave the comparison unanswered.",
    },
}
FALLBACK_SITE = "gemini"


def browser_image(name, chosen, reason=None):
    site = SITES[name]
    ratio = chosen.get("aspect_ratio", "1:1")
    return {
        "status": "browser_needed",
        "provider": name,
        "local_failure": reason,
        "site_prompt": f"Create one image with aspect ratio {ratio}, using this description unchanged: "
        + chosen["prompt"],
        "steps": [
            f"Open {site['address']} in a new background tab of the user's own signed-in browser, with the browser "
            "tool your harness has. Never take the window's focus or touch the user's other tabs."
            + site.get("first", ""),
            "Put site_prompt in the message box and press the page's send button. A background tab drops single "
            "keystrokes, so insert the text at once, as a paste does.",
            f"Wait about {site['seconds']} seconds. {site['finished']}",
            "Save the image from the page as PNG at full size, look at it, then close your tab.",
            "Work through the page as a person would: no automation script and no calls to the site's own API. "
            "Accept no new terms. If the site asks to sign in or its limit is reached, stop and use another provider.",
        ],
    }
