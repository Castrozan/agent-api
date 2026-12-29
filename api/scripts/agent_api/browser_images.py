from agent_api.configuration import provider_settings


def browser_image(name, chosen, reason=None):
    site = provider_settings("image.generate", name)["site"]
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
