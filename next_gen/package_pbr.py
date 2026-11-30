"""Validate bake channels and pack glTF's occlusion/roughness/metallic map."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter


def checked_image(path):
    with Image.open(path) as image:
        if image.size != (2048, 2048):
            raise ValueError(f"Unexpected atlas size in {path}")
        return image.copy()


def package(source, bakes, asset, source_stem):
    for level in range(4):
        stem = f"apex-{asset}-lod{level}"
        report_path = bakes / f"{stem}.json"
        report = json.loads(report_path.read_text())
        albedo = checked_image(bakes / f"{stem}-albedo.png")
        alpha = albedo.getchannel("A")
        coverage = alpha.histogram()[255]
        if coverage < 2048 * 2048 // 2:
            raise ValueError(f"Incomplete albedo coverage in {stem}")
        core = alpha.filter(ImageFilter.MinFilter(5))
        normal = checked_image(bakes / f"{stem}-normal-projected.png").convert("RGB")
        self_normal = checked_image(bakes / f"{stem}-normal-self.png").convert("RGB")
        invalid = normal.getchannel("B").point([255] * 128 + [0] * 128)
        affected_core = ImageChops.multiply(core, invalid).histogram()[255]
        normal.paste(self_normal, mask=invalid)
        remaining = sum(normal.getchannel("B").histogram(core)[:128])
        if remaining or affected_core > coverage / 100:
            raise ValueError(f"Normal projection outside tolerance in {stem}")
        normal.save(bakes / f"{stem}-normal.png")
        authored_ao = checked_image(source / "textures" / f"{source_stem}-lod{level}-ao.png")
        ao = authored_ao.convert("RGB").getchannel("R")
        ao.save(bakes / f"{stem}-ao.png")
        roughness = checked_image(bakes / f"{stem}-roughness.png").getchannel("R")
        metallic = checked_image(bakes / f"{stem}-metallic.png").getchannel("R")
        emissive = checked_image(bakes / f"{stem}-emissive.png").convert("RGB")
        Image.merge("RGB", (ao, roughness, metallic)).save(bakes / f"{stem}-orm.png")
        report.update({
            "opaque_albedo_texels": coverage,
            "normal_core_texels": core.histogram()[255],
            "projected_normals_replaced_in_core": affected_core,
            "invalid_normal_blue_remaining_in_core": remaining,
            "emissive_rgb_extrema": emissive.getextrema(),
            "ao_source": f"{source_stem}-lod{level}-ao.png",
            "orm_channels": ["occlusion", "roughness", "metallic"],
            "sha256": {
                channel: sha256((bakes / f"{stem}-{channel}.png").read_bytes()).hexdigest()
                for channel in ("albedo", "normal", "ao", "roughness", "metallic", "emissive", "orm")
            },
        })
        report_path.write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("bakes", type=Path)
    parser.add_argument("asset")
    parser.add_argument("source_stem")
    args = parser.parse_args()
    package(args.source, args.bakes, args.asset, args.source_stem)


if __name__ == "__main__":
    main()
