#!/usr/bin/env python3
"""Publish a finished lesson so every connected device loads it on its own.

    python3 tools/publish_lesson.py lesson.json
    python3 tools/publish_lesson.py notes.json      (Claude's notes on recordings, see REVIEW.md; Spanish notes use the id "notes-es", Farsi notes "notes-fa")

Makes a new random key for this lesson, encrypts the lesson into packs/, wraps the key
for every device listed in keys/devices.json (using each device's public key, so no secret
is needed or stored), and lists the lesson in packs/index.json. Then commit and push to
both main and gh-pages. Running it again on a lesson with the same "id" replaces that
lesson; devices keep their progress on phrases whose ids are unchanged.
"""
import json, os, re, secrets, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from encrypt_pack import encrypt
from add_device import wrap

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    data = open(sys.argv[1], "rb").read()
    lesson = json.loads(data)
    notes = lesson.get("format") == "pron-notes-1" and lesson.get("notes")   # Claude's notes on recordings travel the same way
    if not notes and (lesson.get("format") != "pron-pack-1" or not lesson.get("cards")):
        raise SystemExit("not a lesson or a notes file in the app's format")
    idx_path = os.path.join(ROOT, "packs", "index.json")
    idx = json.load(open(idx_path))
    lid = str(lesson.get("id") or "notes") if notes else str(lesson["id"])   # French notes go out as "notes", Spanish as "notes-es", Farsi as "notes-fa"
    entry = next((p for p in idx["packs"] if p.get("lesson") == lid), None)
    if entry is None:
        n = 1 + max([int(m.group(1)) for p in idx["packs"] for m in [re.match(r"p(\d+)\.bin$", p["file"])] if m] or [0])
        entry = {"file": f"p{n}.bin", "rev": 0, "key": f"k{n}", "lesson": lid}
        idx["packs"].append(entry)
    entry["rev"] += 1
    key = secrets.token_bytes(16)
    open(os.path.join(ROOT, "packs", entry["file"]), "wb").write(encrypt(key.hex(), data))
    devices = json.load(open(os.path.join(ROOT, "keys", "devices.json")))["devices"]
    if not devices:
        raise SystemExit("no devices are connected yet")
    for d in devices:
        path = os.path.join(ROOT, "keys", d["id"] + ".json")
        f = json.load(open(path)) if os.path.exists(path) else {"v": 1, "keys": []}
        f["keys"] = [k for k in f["keys"] if k["id"] != entry["key"]] + [wrap(bytes.fromhex(d["pub"]), entry["key"], key)]
        json.dump(f, open(path, "w"))
    json.dump(idx, open(idx_path, "w"))
    what = f"notes on {len(lesson['notes'])} phrases" if notes else f"“{lesson.get('title', lid)}”"
    print(f"published {what} as {entry['file']} (rev {entry['rev']}) for {len(devices)} devices")


if __name__ == "__main__":
    main()
