"""Generate ten packs, render their art and grade every post before approval."""
import argparse
import csv
import io
import json
import re
from pathlib import Path
from PIL import Image
from artwork import render
from generator import ROOT, PLATFORMS, generate, provider

# Expected concepts are set from the inputs, independently of the writer.
CONCEPTS = [
    ("ring", "birthday"), ("chocolate", "Eid"), ("bracelet", "friend"),
    ("ring", "anniversary"), ("chocolate", "thank"), ("bracelet", "birthday"),
    ("box", "friend"), ("basket", "baby"), ("plate", "booklet"), ("ring", "bracelet"),
]
LIMITS = {"linkedin": 700, "x": 279, "instagram": 450}

def checklist(platform, text, concepts, banned):
    prose=re.sub(r"(?:\s+#\w+)+\s*$","",text).strip()
    sentences=[s for s in re.split(r"[?!.]+",prose) if s.strip()]
    topic=all(re.search(term,prose,re.I) for term in concepts)
    plain=bool(sentences) and all(len(s.split())<=20 for s in sentences)
    style={"linkedin":len(re.split(r"\n\s*\n",text.strip()))==2,
           "x":"\n" not in text and not re.search(r"https?://|#\w",text),
           "instagram":bool(re.search(r"(?:\s+#\w+){2,3}$",text)) and 2<=len(re.findall(r"#\w+",text))<=3}
    invitation = re.search(
        r"\b(?:message us|DM (?:us|to)|visit (?:us|our|the|Wrist)|order (?:by|via|from|yours|now)|"
        r"shop (?:our|the|at|with)|browse (?:our|the)|stop by|drop by|come (?:by|in)|"
        r"contact us|send us|see us|place (?:your|an) order)\b", prose.replace("Wrist.Hive", "Wrist"), re.I)
    return {"tone":bool(topic and plain and style[platform] and not re.search(r"[?؟]", prose)),
            "length":0<len(text)<=LIMITS[platform],
            "no_banned_phrase":not any(term in text.casefold() for term in banned),
            "call_to_action":bool(invitation)}

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    ideas=json.loads((ROOT/"ideas.json").read_text(encoding="utf-8"))
    assert len(ideas)==len(CONCEPTS)==10
    voice=(ROOT/"prompts/voice.md").read_text(encoding="utf-8")
    banned=next(s.split(":",1)[1] for s in voice.splitlines() if s.startswith("Avoid these phrases:"))
    banned=[term.strip().casefold() for term in banned.split("|")]
    runs,rows=[],[]
    for i,(idea,concepts) in enumerate(zip(ideas,CONCEPTS),1):
        pack=generate(idea)
        with Image.open(io.BytesIO(render(idea,pack))) as image:
            assert image.size==(1080,1080) and image.format=="PNG"
            image.verify()
        runs.append({"id":i,"idea":idea,"writer":provider(),"pack":pack})
        for platform in PLATFORMS:
            draft=pack[platform]
            scores=checklist(platform,draft,concepts,banned)
            rows.append({"idea_id":i,"platform":platform,"characters":len(draft),
                         **scores,"pass":all(scores.values())})
    (out/"runs.json").write_text(json.dumps(runs,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    with (out/"scores.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    passed=sum(r["pass"] for r in rows)
    print(f"{provider()}: {passed}/{len(rows)} drafts passed ({passed/len(rows):.1%}); 10 PNGs verified.")
    for key in ("tone","length","no_banned_phrase","call_to_action"):
        print(f"{key}: {sum(r[key] for r in rows)}/{len(rows)}")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT/"local"/"evaluation")
    run(parser.parse_args().out)

