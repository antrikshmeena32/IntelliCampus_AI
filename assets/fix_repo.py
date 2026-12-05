import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
CORRUPTED_DB = BASE_DIR / "intellicampus_features.db"
TARGET_LOGO = ASSETS_DIR / "jecrc_logo.jpg"
REQ_FILE = BASE_DIR / "requirements.txt"


def delete_corrupted_db() -> None:
    if CORRUPTED_DB.exists():
        CORRUPTED_DB.unlink()
        print(f"Deleted corrupted file: {CORRUPTED_DB}")
    else:
        print("No corrupted intellicampus_features.db found.")


def locate_and_save_logo() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if TARGET_LOGO.exists() and TARGET_LOGO.stat().st_size > 2000:
        print(f"Logo already present at: {TARGET_LOGO}")
        return

    search_roots = [
        BASE_DIR,
        ASSETS_DIR,
        Path.home() / "Downloads",
        Path.home() / "Desktop",
        Path.home() / "Pictures",
        Path.home() / "OneDrive" / "Desktop",
        Path.home() / "OneDrive" / "Pictures",
    ]
    preferred_names = [
        "jecrc_logo.jpg",
        "jecrc_logo.jpeg",
        "jecrc_logo.png",
        "jecrc logo.jpg",
        "jecrc logo.jpeg",
        "jecrc logo.png",
        "jecrc-logo.jpg",
        "jecrc-logo.png",
    ]

    found_file: Path | None = None
    for root in search_roots:
        if not root.exists():
            continue
        for name in preferred_names:
            candidate = root / name
            if candidate.exists() and candidate.is_file() and candidate.stat().st_size > 2000:
                found_file = candidate
                break
        if found_file:
            break

    if not found_file:
        for root in search_roots:
            if not root.exists():
                continue
            for p in root.rglob("*"):
                if p.is_file() and "jecrc" in p.name.lower() and "logo" in p.name.lower():
                    if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and p.stat().st_size > 2000:
                        found_file = p
                        break
            if found_file:
                break

    if not found_file:
        print("Could not auto-find a JECRC logo file. Place your image at assets/jecrc_logo.jpg.")
        return

    if found_file.suffix.lower() in {".jpg", ".jpeg"}:
        shutil.copy2(found_file, TARGET_LOGO)
        print(f"Copied '{found_file}' -> '{TARGET_LOGO}'")
    else:
        try:
            from PIL import Image

            with Image.open(found_file) as img:
                img.convert("RGB").save(TARGET_LOGO, format="JPEG", quality=95)
            print(f"Converted '{found_file}' -> '{TARGET_LOGO}'")
        except Exception:
            fallback_target = ASSETS_DIR / f"jecrc_logo{found_file.suffix.lower()}"
            shutil.copy2(found_file, fallback_target)
            print(f"Copied '{found_file}' -> '{fallback_target}'")


def ensure_requirements() -> None:
    if not REQ_FILE.exists() or REQ_FILE.stat().st_size == 0:
        REQ_FILE.write_text("streamlit\npandas\npypdf\n", encoding="utf-8")
        print("Populated empty requirements.txt")


def main() -> None:
    delete_corrupted_db()
    locate_and_save_logo()
    ensure_requirements()
    print("Cleanup complete.")


if __name__ == "__main__":
    main()