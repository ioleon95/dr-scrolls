"""Build private web card art and an offline creator from a Rival Rites checkout."""
import argparse
import base64
import io
import json
import re
from pathlib import Path

from PIL import Image
from native_reference import native_reference


def web_image(path, bounds):
    with Image.open(path) as source:
        image = source.convert("RGBA")
        image.thumbnail(bounds, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        image.save(buf, "WEBP", quality=90, method=5)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def script_json(data):
    return json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Directory containing DCC and RivalRites")
    parser.add_argument("output", type=Path, help="Private output directory outside the web repository")
    parser.add_argument("--catalog", type=Path, help="Fresh private JSON exported from Unreal")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    if output == repo or repo in output.parents:
        parser.error("Choose a private directory outside the app repository.")
    catalog_file = args.catalog or args.checkout / "RivalRites/SourceData/Verses/verses.json"
    catalog = json.loads(catalog_file.read_text(encoding="utf-8-sig"))
    reference = native_reference(args.checkout / "RivalRites", catalog)
    source = args.checkout / "DCC/UI"
    ui = source / "Adobe/Photoshop"
    frames = {tier: web_image(ui / f"UI_Verse_{file}.png", (600,820))
              for tier, file in (("Standard","Standard"), ("Doctrine","Doctrine"), ("Sacred","Sacred"), ("Divine","Devine"))}
    traits = {file.stem.removeprefix("UI_MoralTrait_"): web_image(file, (80,80))
              for file in sorted(ui.glob("UI_MoralTrait_*.png"))}
    illustrations = {}
    for verse in catalog["verses"]:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", verse["id"]):
            raise ValueError("Unexpected illustration asset ID")
        file = source / "VerseIllustrations" / ("T_Verse_" + verse["id"].replace("-", "_") + ".png")
        if file.is_file():
            illustrations[verse["name"]] = web_image(file, (400,200))
    art = dict(frames=frames, traits=traits, illustrations=illustrations)
    output.mkdir(exist_ok=True, parents=True)
    (output / "reference.json").write_text(script_json(reference), encoding="utf-8")
    (output / "card-art.json").write_text(script_json(art), encoding="utf-8")
    html = (repo / "scrolls.html").read_text(encoding="utf-8")
    # File mode never contacts the NAS and keeps its drafts separate from network editions.
    html = html.replace('<script src="verses.js"></script>', '<script>window.RR_LOCAL_EDITION=true;window.DR_VERSES=' +
                        script_json(catalog) + ';window.RR_REFERENCE=' + script_json(reference) + ';window.RR_CARD_ART=' + script_json(art) + ';</script>')
    html = html.replace('</head>', '<style>.modebar,#nasSaveTop,#ghSync{display:none}</style></head>')
    (output / "Verse Creator.html").write_text(html, encoding="utf-8")
    print(f"{len(catalog['verses'])} Verses, {len(illustrations)} illustrations, {len(frames)} frames, {len(traits)} trait icons")


if __name__ == "__main__":
    main()
