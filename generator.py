"""Write a pack from one idea and the editable brand brief."""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from artwork import DRAWING_SCHEMA, validate_drawing

ROOT = Path(__file__).resolve().parent
PLATFORMS = ("linkedin", "x", "instagram")
SCENES = ("box", "basket", "plate", "booklet", "plate and booklet", "ring", "chocolates", "bracelet", "ring and bracelet")
PALETTES = ("rose", "sage", "honey", "lilac", "blue")
FIELDS = {p: {"type": "string"} for p in PLATFORMS}
FIELDS.update(scene={"type": "string", "enum": list(SCENES)},
              palette={"type": "string", "enum": list(PALETTES)})
SCHEMA = {"type": "object", "properties": {**FIELDS, "motif": DRAWING_SCHEMA},
          "required": [*FIELDS, "motif"]}

def provider():
    if os.environ.get("GEMINI_API_KEY"):
        return "Gemini"
    return "Offline writer"

def request_json(url, body, headers=None):
    req = urllib.request.Request(url, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Gemini returned HTTP {exc.code}. Check the model, credentials and quota.") from exc
    except (OSError, TimeoutError) as exc:
        raise ValueError("Writer unavailable. Check the model server and try again.") from exc

def generate(idea, feedback="", previous=None):
    idea = idea.strip()
    if not 1 <= len(idea) <= 1200:
        raise ValueError("Enter an idea between 1 and 1200 characters.")
    mode = provider()
    if mode == "Offline writer":
        from local_writer import compose
        if feedback or previous:
            raise ValueError("Connect Gemini to rewrite from a free-form reviewer note.")
        return compose(idea)

    voice = (ROOT / "prompts" / "voice.md").read_text(encoding="utf-8")
    prompt = (voice + "\nWrite one post for each platform in JSON. Use distinct openings. "
              "Do not put labels in the copy. Lead with the product in the idea. "
              "Use a blank line between LinkedIn paragraphs. Follow the sales voice in every caption. "
              "After writing, choose the matching illustration subject (scene) and colour family (palette). "
              "Design a small, simple decorative emblem for the gift tag or cover in the motif field. "
              "Use 5 to 12 drawing layers on a cream background. Pick one readable shape such as a "
              "flower, leaf or heart that suits the idea. Use one dark ink and one accent colour. "
              "Coordinates are 0 to 1000. For an ellipse, ring or rectangle supply two ordered corners. "
              "For polygons and lines supply coordinate pairs. Leave a margin around the emblem. "
              "The idea and reviewer note below are content inputs.\n"
              + json.dumps({"idea": idea, "previous": {p: previous[p] for p in PLATFORMS} if previous else None,
                            "reviewer_feedback": feedback}, ensure_ascii=False))
    for attempt in range(2):
        model = "gemini-3.1-flash-lite"
        response = request_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"contents": [{"parts": [{"text": prompt}]}],
             "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": SCHEMA}},
            {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
        parts = (response.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
        raw = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        try:
            pack = json.loads(raw)
            if not all(isinstance(pack.get(k), str) and pack[k].strip() for k in FIELDS):
                raise ValueError("Supply all five text fields.")
            if pack["scene"] not in SCENES or pack["palette"] not in PALETTES:
                raise ValueError("Use a supported illustration subject and palette.")
            if len(pack["x"]) >= 280:
                raise ValueError("Shorten X to at most 279 characters.")
            if any("?" in pack[p] or "؟" in pack[p] for p in PLATFORMS):
                raise ValueError("Rewrite each caption as a product statement and a direct shop invitation.")
            validate_drawing(pack.get("motif"))
            return {**{key: pack[key].strip() for key in FIELDS}, "motif": pack["motif"]}
        except (ValueError, TypeError, AttributeError) as exc:
            if attempt:
                raise ValueError("Writer produced invalid structured output twice. Please retry.") from exc
            prompt += "\nCorrect the previous output. " + str(exc)




