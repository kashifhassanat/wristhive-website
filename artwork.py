"""Draw a local preview or size a supplied picture for the three posts."""
import hashlib
import io
import math
import random
import re
from PIL import Image, ImageDraw, ImageFilter, ImageOps


SHAPES = ("polygon", "ellipse", "ring", "rectangle", "line")
DRAWING_SCHEMA = {
    "type": "array",
    "items": {"type": "object", "required": ["shape", "color", "points"],
              "properties": {
                  "shape": {"type": "string", "enum": list(SHAPES)},
                  "color": {"type": "string"},
                  "points": {"type": "array", "items": {"type": "integer"}},
              }},
}


def validate_drawing(layers):
    if not isinstance(layers, list) or not 5 <= len(layers) <= 60:
        raise ValueError("Supply 5 to 60 layers for the illustration.")
    for layer in layers:
        if not isinstance(layer, dict) or layer.get("shape") not in SHAPES:
            raise ValueError("Unknown drawing shape.")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(layer.get("color"))):
            raise ValueError("Use six-digit hex colours.")
        coords = layer.get("points")
        if (not isinstance(coords, list) or not 4 <= len(coords) <= 100 or len(coords) % 2
                or any(type(n) is not int or not 0 <= n <= 1000 for n in coords)):
            raise ValueError("Use integer coordinate pairs from 0 to 1000.")
        if layer["shape"] in ("ellipse", "ring", "rectangle"):
            if len(coords) != 4 or coords[0] >= coords[2] or coords[1] >= coords[3]:
                raise ValueError("Use two ordered bounding corners for rectangles and ellipses.")
        if layer["shape"] == "polygon" and len(coords) < 6:
            raise ValueError("A polygon needs three points or more.")


def draw_motif(layers, size):
    validate_drawing(layers)
    image = Image.new("RGB", (size*2, size*2), "#fff4dc")
    brush = ImageDraw.Draw(image)
    for layer in layers:
        coords = [round(n * (image.width - 1) / 1000) for n in layer["points"]]
        points = list(zip(coords[::2], coords[1::2]))
        color = layer["color"]
        shape = layer["shape"]
        if shape == "line":
            brush.line(points, fill=color, width=3, joint="curve")
        elif shape == "ring":
            brush.ellipse(points, outline=color, width=4)
        elif shape == "ellipse":
            brush.ellipse(points, fill=color)
        elif shape == "rectangle":
            brush.rectangle(points, fill=color)
        else:
            brush.polygon(points, fill=color)
    return image.resize((size,size), Image.Resampling.LANCZOS)


def prepare_upload(data):
    try:
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as image:
            if image.width * image.height > 24_000_000:
                raise ValueError("Choose an image smaller than 24 megapixels.")
            image = ImageOps.exif_transpose(image).convert("RGB")
            square = ImageOps.fit(image, (1080, 1080), method=Image.Resampling.LANCZOS)
            output = io.BytesIO()
            square.save(output, format="PNG")
            return output.getvalue()
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Choose a readable PNG, JPEG or WebP image.") from exc


COLOURS = {
    "rose": ("#f6e4df", "#bd756e", "#843f49"),
    "sage": ("#e6eadd", "#91a186", "#4e6959"),
    "honey": ("#f7ebd1", "#c99a55", "#805e38"),
    "lilac": ("#ece5f4", "#a58bb4", "#695277"),
    "blue": ("#e0ebec", "#82a7b1", "#496a80"),
}

def render(idea, pack):
    paper, accent, ink = COLOURS[pack["palette"]]
    rng = random.Random(hashlib.sha256(idea.encode()).digest())
    image = Image.new("RGB", (1080, 1080), paper)
    d = ImageDraw.Draw(image)
    cream, gold = "#fff4dc", "#bd925d"
    shadow = Image.new("RGBA", image.size)
    ImageDraw.Draw(shadow).ellipse((235, 733, 865, 835), fill=(58, 40, 30, 65))
    image.paste(shadow := shadow.filter(ImageFilter.GaussianBlur(22)), mask=shadow)
    def branch(x, y, direction):
        for i in range(8):
            xx, yy = x + direction * i * 13, y - i * 21
            d.line((xx, yy, xx+direction*13, yy-21), fill="#6c7861", width=4)
            d.ellipse((xx-17, yy-17, xx+4, yy), fill="#899781")
            d.ellipse((xx+3, yy-21, xx+22, yy-7), fill="#aab396")
    def tag(x, y, size):
        d.rounded_rectangle((x-7,y-7,x+size+7,y+size+7),8,fill=cream,outline=gold,width=3)
        if pack.get("motif"):
            image.paste(draw_motif(pack["motif"],size),(x,y))
        else:
            cx,cy=x+size//2,y+size//2
            petals = rng.choice((4,5,6))
            for i in range(petals):
                a = math.tau*i/petals
                px,py = cx+12*math.cos(a),cy+12*math.sin(a)
                d.ellipse((px-9,py-9,px+9,py+9),fill=accent)
            d.ellipse((cx-6,cy-6,cx+6,cy+6),fill=gold)
    def bow(cx, cy):
        for side in (-1, 1):
            d.polygon([(cx,cy),(cx+side*25,cy),(cx+side*66,cy+91),
                       (cx+side*42,cy+78),(cx+side*29,cy+92)],fill=accent)
            loop = [(0,0),(19,-32),(52,-60),(82,-67),(101,-62),(110,-45),
                    (103,-27),(81,-13),(39,-3),(12,4)]
            d.polygon([(cx+side*x,cy+y) for x,y in loop],fill=accent,outline=ink,width=4)
            fold = [(10,-5),(53,-45),(78,-52),(84,-46),(71,-36),(36,-17)]
            d.polygon([(cx+side*x,cy+y) for x,y in fold],fill=cream)
        d.rounded_rectangle((cx-16,cy-13,cx+16,cy+13),7,fill=ink)
    def box():
        d.polygon([(243,456),(529,546),(835,438),(835,684),(532,807),(243,702)],fill=accent,outline=ink,width=6)
        d.polygon([(532,545),(835,438),(835,684),(532,807)],fill=ink)
        d.polygon([(222,430),(524,335),(853,411),(551,533)],fill=cream,outline=ink,width=6)
        d.polygon([(222,430),(551,533),(551,575),(222,470)],fill="#eccfa5",outline=ink,width=5)
        d.polygon([(551,533),(853,411),(853,451),(551,575)],fill=gold,outline=ink,width=5)
        d.polygon([(359,387),(396,375),(717,466),(678,482)],fill=accent)
        d.polygon([(366,480),(409,493),(711,376),(670,367)],fill=accent)
        d.polygon([(368,515),(411,529),(411,756),(368,740)],fill=cream)
        bow(539,421)
        d.line((484,491,470,603),fill=ink,width=3)
        tag(438,602,64)
    def basket():
        d.arc((304,258,777,756),180,360,fill=ink,width=29)
        d.arc((310,261,771,750),180,360,fill=gold,width=8)
        d.polygon([(225,529),(840,529),(753,750),(637,801),(425,801),(317,750)],fill="#d7ad76",outline=ink,width=6)
        for i in range(12):
            x=248+i*51
            d.line((x,552,345+i*33,749),fill=gold,width=9)
        for y in range(575,750,31):
            margin=(y-550)//3
            d.line((251+margin,y,813-margin,y),fill=ink,width=3)
        d.ellipse((221,479,847,587),fill=cream,outline=ink,width=8)
        # A rolled blanket and a teddy sit behind the woven rim.
        for x,y in [(295,452),(359,434),(425,460)]:
            d.rounded_rectangle((x,y-42,x+74,538),28,fill=accent,outline=ink,width=4)
            d.arc((x+9,y-30,x+63,y+12),10,340,fill=cream,width=5)
        for x in (554,681):
            d.ellipse((x-27,372,x+27,426),fill=gold,outline=ink,width=4)
        d.ellipse((545,380,691,514),fill="#d8ad7a",outline=ink,width=4)
        for x in (583,651):
            d.ellipse((x-5,429,x+5,441),fill="#382e29")
        d.ellipse((596,447,640,485),fill=cream)
        d.ellipse((609,449,627,462),fill=ink)
        d.rounded_rectangle((549,490,688,538),20,fill=accent,outline=ink,width=3)
        d.arc((221,479,847,587),0,180,fill=ink,width=11)
        bow(558,570)
        tag(618,624,58)
    def plate(cx,cy,r):
        for radius,col in [(r,ink),(r-8,gold),(r-17,cream),(r-32,accent),(r-38,cream)]:
            d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill=col)
        for i in range(32):
            a=math.tau*i/32
            x,y=cx+(r-53)*math.cos(a),cy+(r-53)*math.sin(a)
            d.ellipse((x-4,y-4,x+4,y+4),fill=gold)
        branch(cx-30,cy+74,1)
        if pack.get("motif"):
            tag(cx-32,cy-36,64)
    def booklet(x,y,w,h):
        d.rounded_rectangle((x+11,y+15,x+w+12,y+h+16),12,fill=ink)
        d.rounded_rectangle((x+4,y+8,x+w+8,y+h+10),12,fill=cream,outline=gold,width=3)
        d.rounded_rectangle((x,y,x+w,y+h),10,fill=accent,outline=ink,width=5)
        d.rounded_rectangle((x+26,y+20,x+w-19,y+h-21),10,outline=cream,width=3)
        d.line((x+18,y+4,x+18,y+h-3),fill=ink,width=5)
        cx,cy=x+w//2,y+h//2
        d.polygon([(cx,cy-64),(cx+51,cy),(cx,cy+64),(cx-51,cy)],outline=cream,width=4)
        d.ellipse((cx-12,cy-12,cx+12,cy+12),fill=gold)
        if pack.get("motif"):
            tag(cx-24,cy-24,48)
        d.polygon([(x+w-58,y+h-1),(x+w-30,y+h-1),(x+w-30,y+h+42),
                   (x+w-44,y+h+31),(x+w-58,y+h+42)],fill=gold)
    def ring(cx,cy,r):
        bounds=(cx-r,cy-r,cx+r,cy+r)
        d.ellipse(bounds,outline=ink,width=24)
        d.ellipse((cx-r+4,cy-r+4,cx+r-4,cy+r-4),outline=gold,width=13)
        y=cy-r
        d.polygon([(cx-60,y-24),(cx-36,y-54),(cx+36,y-54),(cx+60,y-24),(cx,y+28)],fill=accent,outline=ink,width=4)
        d.line([(cx-60,y-24),(cx+60,y-24),(cx,y+28),(cx-16,y-24),(cx,y-54)],fill=cream,width=4)
    def bracelet(cx,cy,r):
        for i in range(20):
            angle=math.tau*i/20
            x,y=cx+r*math.cos(angle),cy+r*.78*math.sin(angle)
            d.ellipse((x-25,y-24,x+25,y+24),fill=accent if i%4 else gold,outline=ink,width=3)
            d.ellipse((x-12,y-14,x-4,y-7),fill=cream)
    scene=pack["scene"]
    if scene=="box": box()
    elif scene=="basket": basket()
    elif scene=="plate": plate(541,541,251)
    elif scene=="booklet": booklet(354,290,352,456)
    elif scene=="ring": ring(535,570,168)
    elif scene=="bracelet": bracelet(540,570,225)
    elif scene=="ring and bracelet":
        bracelet(590,550,193)
        ring(365,660,85)
    elif scene=="chocolates":
        d.rounded_rectangle((273,340,807,722),22,fill=accent,outline=ink,width=8)
        d.rounded_rectangle((292,359,788,703),12,fill=cream)
        for col in range(3):
            for row in range(2):
                x,y=311+col*156,381+row*153
                d.rounded_rectangle((x,y,x+143,y+136),24,fill="#563323",outline=gold,width=4)
                for offset in (0,22,44):
                    d.arc((x+12+offset,y+18,x+84+offset,y+113),25,155,fill="#c79469",width=6)
    elif scene=="plate and booklet":
        plate(461,516,214)
        booklet(592,457,203,288)
    if scene in ("ring","bracelet","ring and bracelet","chocolates"):
        tag(706,735,64)
    # Frame the gift closely enough to read in the post list as well as in the preview.
    image = image.crop((107,130,973,996)).resize((1080,1080),Image.Resampling.LANCZOS)
    output=io.BytesIO()
    image.quantize(colors=128).save(output,format="PNG")
    return output.getvalue()

