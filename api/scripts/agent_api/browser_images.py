from agent_api.configuration import (
    job_settings,
    provider_settings,
    refused_options,
)


ATTACH_SCRIPTS = {
    "add_input": """() => {
  const input = Object.assign(document.createElement("input"), {
    type: "file", multiple: true, id: "pictures-to-paste", ariaLabel: "Pictures to paste",
  });
  input.style.cssText = "position:fixed;top:0;left:0;z-index:99999";
  document.body.append(input);
  return "added";
}""",
    "paste": """() => {
  const input = document.getElementById("pictures-to-paste");
  const clipboardData = new DataTransfer();
  for (const file of input.files) clipboardData.items.add(file);
  input.remove();
  const box = [...document.querySelectorAll("[contenteditable=true], textarea")]
    .find((element) => element.getClientRects().length);
  box.focus();
  box.dispatchEvent(new ClipboardEvent("paste", { clipboardData, bubbles: true, cancelable: true }));
  return clipboardData.files.length + " pasted";
}""",
}


def browser_providers():
    return [
        {
            "provider": name,
            "execution": "steps for the agent in the user's signed-in browser",
            "requires_payment": settings["paid"],
            "operations": ["text_to_image", "references_to_image", "edit_image"],
            "references": {"maximum": settings["site"]["maximum_references"]},
            "takes": ["prompt", "aspect_ratio", *settings["options"]],
        }
        for name, settings in job_settings("image.generate")["providers"].items()
        if "site" in settings
    ]


def site_prompt(chosen):
    references = chosen.get("references", [])
    ratio = chosen.get("aspect_ratio", None if references else "1:1")
    parts = ["Create one image"]
    if ratio:
        parts.append(f"with aspect ratio {ratio}")
    if len(references) == 1:
        parts.append("from the attached picture")
    if len(references) > 1:
        parts.append(f"from the {len(references)} attached pictures")
    if not ratio:
        parts.append("and in the shape of the first attached picture")
    return " ".join(parts) + ", using this description unchanged: "


def attach_steps(references):
    if not references:
        return []
    return [
        f"Attach these files, in this order: {', '.join(references)}. A background tab opens no file chooser, so run "
        "attach_scripts.add_input in the page with your browser tool, give the files to the input labelled "
        "'Pictures to paste' with the tool's file upload, then run attach_scripts.paste. Nothing touches the user's "
        "clipboard. Go on only when a screenshot shows every picture in the message box.",
    ]


def browser_image(name, chosen, reason=None):
    site = provider_settings("image.generate", name)["site"]
    references = chosen.get("references", [])
    return {
        "status": "browser_needed",
        "provider": name,
        "local_failure": reason,
        "left_out": refused_options("image.generate", name, chosen),
        "references": references,
        "attach_scripts": ATTACH_SCRIPTS if references else None,
        "site_prompt": site_prompt(chosen) + chosen["prompt"],
        "steps": [
            f"Open {site['address']} in a new background tab of the user's own signed-in browser, with the browser "
            "tool your harness has. Never take the window's focus or touch the user's other tabs."
            + site.get("first", ""),
            *attach_steps(references),
            "Put site_prompt in the message box and press the page's send button. A background tab drops single "
            "keystrokes and may ignore a click, so insert the text at once, as a paste does, and press the button with "
            "its own click() if a normal click does nothing.",
            f"Wait about {site['seconds']} seconds. {site['finished']}",
            "Save the image from the page as PNG at full size, look at it, then close your tab.",
            "Work through the page as a person would: no automation script and no calls to the site's own API. "
            "Accept no new terms. If the site asks to sign in or its limit is reached, stop and use another provider.",
        ],
    }
