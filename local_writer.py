"""Local sales copy for product ideas when Gemini is disconnected."""
import re

# Product names are kept separate from the words supplied about the occasion.
PRODUCTS = [
    (r"\brings?\b", "ring", "rings", "#Rings", "lilac"),
    (r"\bbracelets?\b", "bracelet", "bracelets", "#Bracelets", "sage"),
    (r"\bchocolates?\b", "chocolates", "chocolates", "#Chocolates", "honey"),
    (r"\bbaskets?\b", "basket", "gift baskets", "#GiftBasket", "rose"),
    (r"\bbooklets?\b", "booklet", "Nikah booklets", "#NikahBooklet", "blue"),
    (r"\bplates?\b", "plate", "Nikah plates", "#NikahPlate", "sage"),
    (r"\bbox(?:es)?\b", "box", "gift boxes", "#GiftBox", "rose"),
]
OCCASIONS = [
    (r"\bbirthdays?\b", " for a birthday"), (r"\beid\b", " for Eid"),
    (r"\banniversar(?:y|ies)\b", " for an anniversary"), (r"\bthank[- ]you\b", " to say thank you"),
    (r"\bfriends?\b", " for a friend"), (r"\bbab(?:y|ies)\b", " for a new baby"),
    (r"\bcouples?\b", " for the couple"),
]

def compose(idea):
    text = idea.casefold()
    matches = [row for row in PRODUCTS if re.search(row[0], text)]
    if not matches:
        raise ValueError("Try rings, bracelets, chocolates, a gift box, basket, Nikah plate or booklet.")
    _, scene, _, _, palette = matches[0]
    scenes = {row[1] for row in matches}
    if {"plate", "booklet"} <= scenes:
        scene = "plate and booklet"
    elif {"ring", "bracelet"} <= scenes:
        scene = "ring and bracelet"
    products = " and ".join(row[2] for row in matches)
    occasion = next((ending for pattern, ending in OCCASIONS if re.search(pattern, text)), "")
    if "size" in text and "ring" in scenes:
        invite = "Message us for ring sizes."
    elif "visit" in text or "in store" in text:
        invite = "Visit our shop in Sargodha to see them."
    elif "order" in text:
        invite = "DM us to order."
    else:
        invite = "Message us for details."
    tags = " ".join(row[3] for row in matches[:2]) + " #WristHive"
    return {
        "linkedin": f"At Wrist.Hive in Sargodha, we sell {products}{occasion}.\n\n{invite}",
        "x": f"Shop {products}{occasion} at Wrist.Hive. {invite}",
        "instagram": f"Our {products}{occasion}, here at Wrist.Hive. {invite} {tags}",
        "scene": scene, "palette": palette,
    }
