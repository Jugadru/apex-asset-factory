"""Original liveries and common micro-normal texture. Requires Pillow."""
from pathlib import Path
import argparse
import math

from PIL import Image, ImageDraw, ImageFont

from profiles import ASSETS


def fit_font(path, label, points, width):
    for size in range(points, 7, -1):
        font = ImageFont.truetype(path, size)
        if font.getlength(label) <= width:
            return font
    raise ValueError("Sponsor label exceeds the available width")


def livery(path, base, dark, flash, number, sponsor, tagline):
    image = Image.new("RGB", (2048, 1024), dark)
    draw = ImageDraw.Draw(image)
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    draw.rectangle((0, 0, 2047, 920), fill=base)
    for flip in (False, True):
        def polygon(points, color):
            draw.polygon([(x, 920-y if flip else y) for x, y in points], fill=color)
        polygon([(0,0),(2047,0),(2047,145),(1590,133),(1180,114),(960,155),
                 (560,210),(235,198),(0,151)], dark)
        polygon([(0,149),(235,194),(560,204),(970,148),(1320,102),(1565,107),
                 (1310,120),(940,173),(560,229),(230,215),(0,166)], flash)
        polygon([(0,257),(320,286),(445,272),(345,263),(0,235)], dark)
        polygon([(1670,218),(2047,195),(2047,276),(1870,254)], dark)
        side = Image.new("RGBA", (420, 104))
        ink = ImageDraw.Draw(side)
        ink.rounded_rectangle((5, 3, 94, 100), radius=12, fill="#edf2ef")
        ink.text((9, 10), number, font=ImageFont.truetype(font, 63), fill="#15242c")
        ink.text((110, 15), sponsor, font=fit_font(font, sponsor, 37, 300), fill="#f1f6ee")
        ink.text((115, 63), tagline, font=fit_font(font, tagline, 17, 295), fill="#e6f0ec")
        # Opposite flanks have opposite longitudinal orientation.
        if not flip:
            side = side.rotate(180)
        image.paste(side, (790, 611 if flip else 205), side)
    draw.rectangle((0, 452, 2047, 468), fill=dark)
    draw.rectangle((400, 455, 2047, 460), fill=flash)
    draw.rectangle((0, 921, 2047, 1023), fill=base)
    texture = Image.new("RGB", image.size, base)
    texture.paste(image.resize((round(image.width*.72), image.height), Image.Resampling.LANCZOS))
    texture.save(path)


def monoposto_livery(path, body, wing, accent, number, sponsor, tagline, *, modern=False):
    texture = Image.new("RGB", (2048,1024), body)
    draw = ImageDraw.Draw(texture)
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    # Three separate panels correspond to chassis and the two sidepods.
    draw.rectangle((0,0,890,920),fill=wing)
    for flip in (False,True):
        def paint(points, color):
            draw.polygon([(x,920-y if flip else y) for x,y in points],fill=color)
        paint([(0,135),(360,152),(610,188),(890,220),(890,460),(0,460)],body)
        paint([(0,299),(345,341),(560,420),(890,430),(890,460),(0,460)],accent)
        paint([(0,315),(345,355),(560,428),(890,438),(890,460),(0,460)],"#ecebdd")
    if modern:
        for flip in (False,True):
            def stripe(points, fill):
                draw.polygon([(x,920-y if flip else y) for x,y in points],fill=fill)
            stripe([(0,185),(186,218),(337,312),(501,376),(699,392),
                    (570,389),(319,335),(129,251),(0,239)], "#e9edea")
            stripe([(0,211),(174,245),(329,329),(505,382),(671,393),
                    (502,389),(321,336),(164,259),(0,221)], accent)
    badge = Image.new("RGBA",(118,58))
    ink = ImageDraw.Draw(badge)
    ink.rounded_rectangle((2,1,113,56),radius=9,fill="#f1ecdf")
    ink.text((32,-3),number,font=ImageFont.truetype(font,52),fill=wing)
    texture.paste(badge,(717,439),badge)
    for left, x0, x1, band_y in ((True,912,1181,529),(False,1198,1467,813)):
        draw.rectangle((x0,0,x1,920),fill=body)
        draw.polygon([(x0,45),(x1,118),(x1,196),(x0,113)],fill=accent)
        draw.polygon([(x0,724),(x1,681),(x1,767),(x0,839)],fill=wing)
        draw.polygon([(x0,841),(x1,769),(x1,794),(x0,855)],fill=accent)
        label = Image.new("RGBA",(198,75))
        text = ImageDraw.Draw(label)
        text.rounded_rectangle((1,1,196,73),radius=10,fill=wing)
        text.text((8,5),sponsor,font=fit_font(font,sponsor,25,182),fill="#fff5e7")
        text.text((8,43),tagline,font=fit_font(font,tagline,12,181),fill="#dedfd8")
        if left:
            label = label.rotate(180)
        texture.paste(label,(x0+38,band_y),label)
    texture.save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--asset", choices=ASSETS, default="gt")
    parser.add_argument("--sponsor", default="APEX WORKS")
    parser.add_argument("--tagline", default="MOTORSPORT DIVISION")
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    if args.asset == "monoposto-moderno":
        monoposto_livery(output / "livery-ion.png", "#b13c23", "#19272b", "#eddb9e",
                         "08", args.sponsor, args.tagline, modern=True)
        monoposto_livery(output / "livery-ember.png", "#1b8178", "#1c2638", "#e3bb65",
                         "63", args.sponsor, args.tagline, modern=True)
    elif args.asset == "monoposto-2012":
        monoposto_livery(output / "livery-ion.png", "#147bc4", "#10223d", "#fb702d",
                         "26", args.sponsor, args.tagline)
        monoposto_livery(output / "livery-ember.png", "#6f3caa", "#1d1938", "#e3bf46",
                         "52", args.sponsor, args.tagline)
    elif args.asset == "endurance":
        livery(output / "livery-ion.png", "#1748a3", "#121d30", "#efad34",
               "29", args.sponsor, "ENDURANCE WORKS")
        livery(output / "livery-ember.png", "#a02743", "#271b31", "#ecd17e",
               "79", args.sponsor, "ENDURANCE WORKS")
    else:
        livery(output / "livery-ion.png", "#087c8e", "#102934", "#f0ba4f", "17", args.sponsor, args.tagline)
        livery(output / "livery-ember.png", "#b03e27", "#291f27", "#fcdf9e", "42", args.sponsor, args.tagline)
    size = 128
    image = Image.new("RGB", (size, size))
    image.putdata([
        (128 + round(3 * math.sin(x * math.tau / 16)),
         128 + round(3 * math.sin(y * math.tau / 16)), 255)
        for y in range(size) for x in range(size)
    ])
    image.save(output / "micro-normal.png")
    roughness = Image.new("RGB", (size, size))
    roughness.putdata([
        (219 + round(8 * math.sin(x * math.tau / 8) * math.cos(y * math.tau / 8)),) * 3
        for y in range(size) for x in range(size)
    ])
    roughness.save(output / "micro-roughness.png")


if __name__ == "__main__":
    main()
