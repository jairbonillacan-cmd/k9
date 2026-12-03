"""Download official 420x420 Roblox Catalog thumbnails and check public assetdelivery status for the 11 trending female hairstyles."""
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
THUMB_DIR = os.path.join(ROOT, "thumbnails")
MANIFEST_PATH = os.path.join(ROOT, "manifest.json")

HAIR_ITEMS = [
    (113320278187007, "moe princess long wavy hair brown", ["crush", "classmate_girl"]),
    (92665221022756, "Voluminous Layered Blowout Brown", ["mama", "teacher"]),
    (106930030080665, "Curly Wet Salon Hair Doll Blonde", ["classmate_girl_1", "popular", "karen"]),
    (75899827898381, "Baddie Long Wavy Hair Brown w/ Highlights", ["classmate_girl_2", "popular"]),
    (80925007114760, "moe princess long wavy hair black", ["mia", "crush"]),
    (120326139004957, "Cute Anime Girl Hair w/ Moon Clips Black White", ["mia_alt", "classmate_girl_4"]),
    (13251161977, "Braided Ponytail Brown", ["classmate_girl_3", "teacher"]),
    (132992913696734, "Curly Fashionable Girly Waves Brown", ["classmate_girl_5"]),
    (100726750622646, "cute long swirly wavy hair dark brown", ["classmate_girl_6"]),
    (102984879476409, "long dreamy wavy flowy hairstyle in brown", ["classmate_girl_7"]),
    (132261591718352, "Curly Wet Salon Hair Black", ["classmate_girl_8"]),
]


def main():
    os.makedirs(THUMB_DIR, exist_ok=True)
    ids_csv = ",".join(str(x[0]) for x in HAIR_ITEMS)
    thumb_api = f"https://thumbnails.roblox.com/v1/assets?assetIds={ids_csv}&size=420x420&format=Png&isCircular=false"
    print("Querying Roblox Thumbnails API...", flush=True)
    out = subprocess.check_output(["curl.exe", "-sSL", "--max-time", "25", thumb_api], text=True)
    data = json.loads(out)
    by_id = {int(d["targetId"]): d for d in data.get("data", [])}
    print(f"Thumbnails API returned {len(by_id)} entries", flush=True)

    delivery_status = {}
    for aid, name, _usage in HAIR_ITEMS:
        info = by_id.get(aid, {})
        img_url = info.get("imageUrl")
        local_thumb = os.path.join(THUMB_DIR, f"{aid}.png")
        if img_url:
            subprocess.check_call(["curl.exe", "-sSL", "--max-time", "25", "-o", local_thumb, img_url])
        st = subprocess.check_output(
            [
                "curl.exe", "-sS", "--max-time", "15",
                "-o", "NUL", "-w", "%{http_code}",
                f"https://assetdelivery.roblox.com/v2/assetId/{aid}",
            ],
            text=True,
        ).strip()
        delivery_status[aid] = st
        sz = os.path.getsize(local_thumb) if os.path.exists(local_thumb) else 0
        print(f"  {aid:16d} | {name:48s} | thumb={sz:7d}B | assetdelivery={st}", flush=True)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    existing = {int(it["asset_id"]): idx for idx, it in enumerate(manifest["items"])}
    for aid, name, usage in HAIR_ITEMS:
        info = by_id.get(aid, {})
        slug = name.replace("w/", "w").replace(" ", "-")
        entry = {
            "asset_id": aid,
            "name": name,
            "category": "HairAccessory",
            "trending_female_library": True,
            "character_usage": usage,
            "creator": "Roblox Catalog UGC",
            "rolimons_url": f"https://www.rolimons.com/item/{aid}",
            "roblox_url": f"https://www.roblox.com/es/catalog/{aid}/{slug}",
            "thumbnail_api_state": info.get("state", "Unknown"),
            "thumbnail_url": info.get("imageUrl", ""),
            "local_thumbnail": f"assets_roblox_catalog/thumbnails/{aid}.png",
            "assetdelivery_public_http": delivery_status.get(aid, ""),
            "local_mesh": None,
            "status": "thumbnail_verified_ready_for_layered_ugc_modeling",
        }
        if aid in existing:
            manifest["items"][existing[aid]].update(entry)
        else:
            manifest["items"].append(entry)

    manifest["total_items"] = len(manifest["items"])
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"Updated manifest.json -> total_items = {manifest['total_items']}", flush=True)


if __name__ == "__main__":
    main()
