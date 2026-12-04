"""One-off clean-up (2026-11-29): remove the storage files of the deleted templates and gifts.

Run AFTER the SQL that deleted all templates + gifts. From backend/:
    python -m scripts.wipe_old_files          # dry run: only counts
    python -m scripts.wipe_old_files --yes    # really deletes

Removes: template-media/templates/** , gift-uploads/** , gift-media/** except cache/ (shared song cache stays).
"""
import sys

from app.db import MEDIA_BUCKET, TEMPLATE_BUCKET, UPLOADS_BUCKET, db

PAGE = 1000


def walk(bucket: str, prefix: str) -> list[str]:
    """All file paths under prefix (folders are listed as items without an id)."""
    out: list[str] = []
    offset = 0
    while True:
        items = db().storage.from_(bucket).list(prefix, {"limit": PAGE, "offset": offset}) or []
        for it in items:
            path = f"{prefix}/{it['name']}" if prefix else it["name"]
            if it.get("id") is None:
                out += walk(bucket, path)
            else:
                out.append(path)
        if len(items) < PAGE:
            return out
        offset += PAGE


def main() -> None:
    really = "--yes" in sys.argv
    plan = {
        TEMPLATE_BUCKET: walk(TEMPLATE_BUCKET, "templates"),
        UPLOADS_BUCKET: walk(UPLOADS_BUCKET, ""),
        MEDIA_BUCKET: [p for p in walk(MEDIA_BUCKET, "") if not p.startswith("cache/")],
    }
    for bucket, paths in plan.items():
        print(f"{bucket}: {len(paths)} file(s)")
        if really:
            for i in range(0, len(paths), 100):
                db().storage.from_(bucket).remove(paths[i:i + 100])
    print("Deleted." if really else "Dry run. Add --yes to delete.")


if __name__ == "__main__":
    main()
