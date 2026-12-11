#!/usr/bin/env python3
"""Makes a new HeimvuTV release.

    python3 tools/release.py              # next minor version (1.1.0 -> 1.2.0), the monthly release
    python3 tools/release.py --patch      # next patch version (1.2.0 -> 1.2.1), an extra fix
    python3 tools/release.py --dry-run    # show what would happen
    python3 tools/release.py --package-only   # packages for the current version, no new version (used by Publish version)

What it does
1. Works out the release notes:
   - NEXT_RELEASE.md (one "- " line per note), written during the monthly patching, then
   - the commit subjects since the last release (bot commits left out).
   If nothing changed since the last release, it stops without releasing (use --force).
2. Sets the new version everywhere: www/version.json, website/updates/version.json,
   website/updates/changelog.json, Samsung config.xml, LG appinfo.json, Android build.gradle.
3. Builds ready-to-upload packages in dist/release/ and writes dist/release/notes.md.
Prints the new version on the last line."""
import datetime, json, os, re, shutil, subprocess, sys, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BOT_SUBJECTS = re.compile(r"^(Channel check|Update channel directory|Directory:|Auto patch|Revert |Website check|Bump |Release \d|Merge |Initial commit)", re.I)
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def bump(v, kind):
    major, minor, patch = (int(x) for x in v.split("."))
    if minor >= 255:                     # Samsung allows at most 255 per part
        major, minor, patch = major + 1, -1, 0
    return f"{major}.{minor + 1}.0" if kind == "minor" else f"{major}.{minor}.{patch + 1}"


def notes_since(tag):
    rng = f"{tag}..HEAD" if tag else "HEAD"
    subjects = [s for s in git("log", "--format=%s", rng).splitlines() if s and not BOT_SUBJECTS.match(s)]
    notes = []
    for s in subjects:
        s = re.sub(r"^(App|Website|Bot|Bots|Tests|Server|Tools)\s*:\s*", "", s).strip()
        s = s[0].upper() + s[1:] if s else s
        if s and s not in notes:
            notes.append(s)
    return notes


def set_json(path, fn):
    data = json.load(open(path, encoding="utf-8"))
    data = fn(data)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1 if path.endswith("changelog.json") else 2)
        f.write("\n")


def build_packages(new, name, notes):
    subprocess.run([sys.executable, os.path.join(ROOT, "build.py")], cwd=ROOT, check=True, capture_output=True)
    rel = os.path.join(ROOT, "dist", "release")
    os.makedirs(rel, exist_ok=True)

    def zipdir(src, out):
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for base, _, files in os.walk(src):
                for fn in files:
                    full = os.path.join(base, fn)
                    z.write(full, os.path.relpath(full, src))
    zipdir(os.path.join(ROOT, "dist", "samsung-tizen"), os.path.join(rel, f"HeimvuTV-{new}-samsung-tizen.zip"))
    zipdir(os.path.join(ROOT, "dist", "lg-webos"), os.path.join(rel, f"HeimvuTV-{new}-lg-webos.zip"))
    zipdir(os.path.join(ROOT, "platforms", "android-tv"), os.path.join(rel, f"HeimvuTV-{new}-android-tv-project.zip"))
    with open(os.path.join(rel, "notes.md"), "w", encoding="utf-8") as f:
        f.write(f"## HeimvuTV {new} – {name}\n\n" + "\n".join(f"- {n}" for n in notes) +
                "\n\n### Packages\n- **Samsung (Tizen):** open in Tizen Studio, sign, upload to Samsung Seller Office\n"
                "- **LG (webOS):** `ares-package`, upload to LG Seller Lounge\n"
                "- **Android TV / Fire TV:** open in Android Studio, build a signed bundle, upload to Google Play / Amazon Appstore\n")


def main():
    args = sys.argv[1:]
    kind = "patch" if "--patch" in args else "minor"
    dry, force = "--dry-run" in args, "--force" in args
    vpath = os.path.join(ROOT, "www", "version.json")
    cur = json.load(open(vpath, encoding="utf-8"))["version"]
    if "--package-only" in args:                       # packages + notes for the current version
        info = json.load(open(vpath, encoding="utf-8"))
        build_packages(cur, info.get("name", ""), info.get("notes", []))
        print(cur)
        return 0
    last_tag = git("describe", "--tags", "--abbrev=0", "--match", "v*") or ""

    nr_path = os.path.join(ROOT, "NEXT_RELEASE.md")
    written = [l[2:].strip() for l in open(nr_path, encoding="utf-8").read().splitlines() if l.startswith("- ")] if os.path.exists(nr_path) else []
    from_git = notes_since(last_tag)
    if not written and not from_git and not force:
        print("Nothing changed since", last_tag or "the start", "- no release.")
        print("NO_RELEASE")
        return 0
    notes = written or from_git[:12]
    new = bump(cur, kind)
    today = datetime.date.today()
    name = f"{MONTHS[today.month - 1]} {today.year}" + (" (update)" if kind == "patch" else "")
    entry = {"version": new, "date": today.isoformat(), "name": name, "notes": notes}
    print(f"Release {cur} -> {new} ({name})")
    for n in notes:
        print("  -", n)
    if dry:
        print(new)
        return 0

    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(entry, f, ensure_ascii=False, indent=2); f.write("\n")
    upd = os.path.join(ROOT, "website", "updates")
    os.makedirs(upd, exist_ok=True)
    shutil.copy(vpath, os.path.join(upd, "version.json"))
    cl = os.path.join(upd, "changelog.json")
    if not os.path.exists(cl):
        json.dump([], open(cl, "w"))
    set_json(cl, lambda lst: [entry] + [e for e in lst if e.get("version") != new])

    cfg = os.path.join(ROOT, "platforms", "tizen", "config.xml")
    s = open(cfg, encoding="utf-8").read()
    s = re.sub(r'(<widget[^>]*\sversion=")[^"]*(")', lambda m: m.group(1) + new + m.group(2), s, count=1)
    open(cfg, "w", encoding="utf-8").write(s)
    set_json(os.path.join(ROOT, "platforms", "webos", "appinfo.json"), lambda d: {**d, "version": new})
    gradle = os.path.join(ROOT, "platforms", "android-tv", "app", "build.gradle")
    g = open(gradle, encoding="utf-8").read()
    major, minor, patch = (int(x) for x in new.split("."))
    g = re.sub(r"versionCode \d+", f"versionCode {major * 10000 + minor * 100 + patch}", g)
    g = re.sub(r'versionName "[^"]*"', f'versionName "{new}"', g)
    open(gradle, "w", encoding="utf-8").write(g)
    if os.path.exists(nr_path):
        os.remove(nr_path)

    build_packages(new, name, notes)
    print(new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
