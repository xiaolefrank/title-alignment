"""Match ASS subtitle files to MKV files by episode number and copy/move them
into the MKV folder with aligned filenames so mpv will auto-load them.
Optionally also rename both MKV and ASS to '<Title> [EP##]'.

Usage:
    python align_subs.py <mkv_dir> <ass_dir> [--move] [--yes]
    python align_subs.py <mkv_dir> <ass_dir> --rename ["Title"]
    python align_subs.py --history
    python align_subs.py --undo [INDEX]
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_HISTORY_FILE = Path.home() / ".align_subs_history.json"
MAX_HISTORY = 20

# Resolution / codec / source tags that should NOT be read as episode numbers.
# Stripped before episode extraction.
NOISE_RE = re.compile(
    r"(?i)\b(?:"
    r"2160p?|1080p?|720p?|480p?|4k|8k|"
    r"8\s*bit|10\s*bit|x264|x265|h\.?264|h\.?265|hevc|avc|"
    r"aac|flac|opus|ac3|dts|"
    r"bd[-_]?(?:rip|box)?|web[-_]?(?:rip|dl)?|hdr|sdr|hi10p|ma10p|"
    r"crc32|[0-9a-f]{8}"
    r")\b"
)

# Episode-extraction patterns, in priority order. First match wins.
EPISODE_PATTERNS = [
    # S01E12 / s1e12 / S2.E15 / S2 E15 (season and episode allowed to be separated)
    (re.compile(r"[Ss]\d{1,2}[._\s-]*[Ee](\d{1,3})"), 1),
    # 第12话 / 第12集 / 第12話
    (re.compile(r"第\s*(\d{1,3})\s*[话集話]"), 1),
    # E12 / EP12 / Ep.12
    (re.compile(r"\b[Ee][Pp]?\.?\s*(\d{1,3})\b"), 1),
    # - 12 - / - 12 [ / - 12v2 [ / - 12.ass
    (re.compile(r"\s-\s*(\d{1,3})(?:v\d)?\s*(?:[\[\(\-]|\.\w+$|$)"), 1),
    # [12] / [12v2]
    (re.compile(r"\[(\d{1,3})(?:v\d)?\]"), 1),
]


def extract_episode(stem: str) -> int | None:
    """Return the episode number found in a filename stem, or None."""
    cleaned = NOISE_RE.sub(" ", stem)
    for pattern, group in EPISODE_PATTERNS:
        m = pattern.search(cleaned)
        if m:
            try:
                return int(m.group(group))
            except (ValueError, IndexError):
                continue
    return None


# Characters Windows doesn't allow in filenames. Replaced with '_' when sanitizing.
_INVALID_FS_CHARS = re.compile(r'[<>:"/\\|?*]')


def clean_name(title: str, ep: int) -> str:
    """Build a clean filename stem like 'Title [EP01]'."""
    safe = _INVALID_FS_CHARS.sub("_", title).strip().rstrip(".")
    return f"{safe} [EP{ep:02d}]"


def guess_title(stem: str) -> str:
    """Best-effort show title extraction from a video filename stem.

    Strips release-group / source tags at the edges, removes
    resolution/codec noise, removes the episode marker, and normalizes
    '.' / '_' separators to spaces. Works for both Latin and CJK titles.
    """
    s = stem
    # Strip leading [tag] / (tag) groups repeatedly
    prev = None
    while s != prev:
        prev = s
        s = re.sub(r"^\s*(?:\[[^\]]*\]|\([^)]*\))\s*", "", s)
    # Strip trailing [tag] / (tag) groups repeatedly
    prev = None
    while s != prev:
        prev = s
        s = re.sub(r"\s*(?:\[[^\]]*\]|\([^)]*\))\s*$", "", s)
    # Drop noise tokens (resolution / codec / source / CRC32)
    s = NOISE_RE.sub(" ", s)
    # Remove the first matching episode marker
    for pattern, _g in EPISODE_PATTERNS:
        m = pattern.search(s)
        if m:
            s = s[:m.start()] + s[m.end():]
            break
    # Normalize '.' and '_' to spaces; collapse whitespace
    s = re.sub(r"[._]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # Trim leading/trailing dash separators (incl. en/em dash)
    s = re.sub(r"^\s*[-–—]+\s*", "", s)
    s = re.sub(r"\s*[-–—]+\s*$", "", s)
    return s.strip()


@dataclass
class PlanItem:
    """One match: a secondary-file copy/move plus an optional primary rename.

    Generic naming — by default the secondary is an .ass subtitle and the
    primary is an .mkv video, but the same shape works for any A/B file pair
    that shares an episode-number key.
    """
    ep: int
    src: Path                                        # secondary file at its current location
    dst: Path                                        # destination in the primary folder
    primary_rename: tuple[Path, Path] | None = None  # (current_primary_path, new_primary_path)


def _norm_ext(ext: str) -> str:
    """Normalize an extension to a leading-dot lowercase form ('.mkv')."""
    ext = ext.strip().lower()
    if not ext:
        return ""
    if not ext.startswith("."):
        ext = "." + ext
    return ext


def build_plan(
    primary_dir: Path,
    secondary_dir: Path,
    primary_ext: str = ".mkv",
    secondary_ext: str = ".ass",
    rename_title: str | None = None,
) -> tuple[list[PlanItem], list[tuple[Path, str]], list[Path]]:
    """Pair primary files (e.g. .mkv) with matching secondary files
    (e.g. .ass) by episode number.

    If rename_title is given (non-empty), each PlanItem also carries a
    primary_rename plan that targets '<rename_title> [EP##]' for both the
    primary file and the secondary destination filename.

    Returns (plan_items, skipped, secondary_unmatched).
    """
    rt = (rename_title or "").strip()
    pe = _norm_ext(primary_ext) or ".mkv"
    se = _norm_ext(secondary_ext) or ".ass"

    primary_files = sorted(primary_dir.glob(f"*{pe}"))
    secondary_files = sorted(secondary_dir.glob(f"*{se}"))

    sec_by_ep: dict[int, list[Path]] = {}
    sec_unmatched: list[Path] = []
    for sec in secondary_files:
        ep = extract_episode(sec.stem)
        if ep is None:
            sec_unmatched.append(sec)
        else:
            sec_by_ep.setdefault(ep, []).append(sec)

    items: list[PlanItem] = []
    skipped: list[tuple[Path, str]] = []
    for prim in primary_files:
        ep = extract_episode(prim.stem)
        if ep is None:
            skipped.append((prim, "could not extract episode number"))
            continue
        candidates = sec_by_ep.get(ep, [])
        if not candidates:
            skipped.append((prim, f"no {se} for episode {ep}"))
            continue
        if len(candidates) > 1:
            names = ", ".join(c.name for c in candidates)
            skipped.append((prim, f"multiple {se} for episode {ep}: {names}"))
            continue
        src = candidates[0]

        if rt:
            target_stem = clean_name(rt, ep)
            dst = primary_dir / (target_stem + src.suffix)
            new_primary = primary_dir / (target_stem + prim.suffix)
            primary_rename: tuple[Path, Path] | None = None
            if new_primary != prim:
                if new_primary.exists():
                    skipped.append((prim, f"rename target already exists: {new_primary.name}"))
                    continue
                primary_rename = (prim, new_primary)
            items.append(PlanItem(ep=ep, src=src, dst=dst, primary_rename=primary_rename))
        else:
            dst = primary_dir / (prim.stem + src.suffix)
            items.append(PlanItem(ep=ep, src=src, dst=dst))

    return items, skipped, sec_unmatched


def execute_plan(
    items: list[PlanItem], move: bool
) -> tuple[list[PlanItem], list[tuple[PlanItem, str]]]:
    """Run a plan.

    For each item: first do the primary-file rename (if any), then copy/move
    the secondary file. If the rename fails, the secondary step is skipped
    for that item.

    Returns (successful_items, errors) where each error is (item, message).
    """
    successful: list[PlanItem] = []
    errors: list[tuple[PlanItem, str]] = []
    for item in items:
        if item.primary_rename is not None:
            src_prim, dst_prim = item.primary_rename
            try:
                shutil.move(str(src_prim), str(dst_prim))
            except OSError as e:
                errors.append((item, f"could not rename primary file: {e}"))
                continue
        try:
            if move:
                shutil.move(str(item.src), str(item.dst))
            else:
                shutil.copy2(str(item.src), str(item.dst))
        except OSError as e:
            errors.append((item, str(e)))
            continue
        successful.append(item)
    return successful, errors


# ---------- History / undo ----------

def _resolve_history_path(history_path: Path | None) -> Path:
    # Look up the module-level default at call time so it can be monkey-patched.
    return history_path if history_path is not None else DEFAULT_HISTORY_FILE


def load_history(history_path: Path | None = None) -> list[dict]:
    """Return all recorded operations, newest first."""
    path = _resolve_history_path(history_path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return data


def _save_history(history_path: Path, records: list[dict]) -> None:
    try:
        history_path.write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def record_operation(
    op: str,
    items: list[PlanItem],
    history_path: Path | None = None,
) -> None:
    """Append a successful operation to the history file. Newest first.

    Each pair entry stores src/dst for the secondary op, plus optional
    primary_from / primary_to fields when the item also renamed a primary
    file.
    """
    if not items:
        return
    path = _resolve_history_path(history_path)
    records = load_history(path)
    pairs: list[dict] = []
    for it in items:
        entry: dict = {"src": str(it.src), "dst": str(it.dst)}
        if it.primary_rename is not None:
            entry["primary_from"] = str(it.primary_rename[0])
            entry["primary_to"] = str(it.primary_rename[1])
        pairs.append(entry)
    records.insert(0, {
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        "op": op,
        "pairs": pairs,
    })
    if len(records) > MAX_HISTORY:
        records = records[:MAX_HISTORY]
    _save_history(path, records)


def undo_operation(
    record: dict,
) -> tuple[list[dict], list[tuple[Path, str]]]:
    """Reverse a recorded operation.

    For each pair: first reverse the secondary op (delete for copy,
    move-back for move), then reverse any primary-file rename.
    Returns (succeeded_entries, errors).
    """
    op = record.get("op")
    succeeded: list[dict] = []
    errors: list[tuple[Path, str]] = []
    for entry in record.get("pairs", []):
        src = Path(entry["src"])
        dst = Path(entry["dst"])
        # Accept legacy 'mkv_from'/'mkv_to' keys from history files written by
        # earlier versions of this tool.
        primary_from = entry.get("primary_from") or entry.get("mkv_from")
        primary_to = entry.get("primary_to") or entry.get("mkv_to")

        # Reverse the secondary op
        try:
            if not dst.exists():
                errors.append((dst, "file no longer at destination"))
                continue
            if op == "copy":
                dst.unlink()
            elif op == "move":
                if src.exists():
                    errors.append((dst, f"original path now occupied: {src}"))
                    continue
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst), str(src))
            else:
                errors.append((dst, f"unknown operation type: {op!r}"))
                continue
        except OSError as e:
            errors.append((dst, str(e)))
            continue

        # Reverse the primary-file rename if any. Failures here are reported
        # but the entry still counts as "succeeded" — the secondary portion
        # was undone, so we don't want the undo loop to revisit it.
        if primary_from and primary_to:
            pf = Path(primary_from)
            pt = Path(primary_to)
            try:
                if not pt.exists():
                    errors.append((pt, "renamed primary file no longer at expected path"))
                elif pf.exists():
                    errors.append((pt, f"original primary path now occupied: {pf}"))
                else:
                    shutil.move(str(pt), str(pf))
            except OSError as e:
                errors.append((pt, f"could not rename primary back: {e}"))

        succeeded.append(entry)
    return succeeded, errors


def remove_history_pairs(
    record_index: int,
    succeeded_entries: list[dict],
    history_path: Path | None = None,
) -> None:
    """After an undo, drop the succeeded pairs from the record.
    If the record has nothing left, remove the whole entry.
    """
    path = _resolve_history_path(history_path)
    records = load_history(path)
    if not (0 <= record_index < len(records)):
        return
    record = records[record_index]
    done_set = {(e["src"], e["dst"]) for e in succeeded_entries}
    remaining = [e for e in record.get("pairs", []) if (e["src"], e["dst"]) not in done_set]
    if remaining:
        record["pairs"] = remaining
        records[record_index] = record
    else:
        records.pop(record_index)
    _save_history(path, records)


def delete_history_entry(
    record_index: int, history_path: Path | None = None
) -> None:
    path = _resolve_history_path(history_path)
    records = load_history(path)
    if 0 <= record_index < len(records):
        records.pop(record_index)
        _save_history(path, records)


def _entry_primary_to(p: dict) -> str | None:
    return p.get("primary_to") or p.get("mkv_to")


def _entry_primary_from(p: dict) -> str | None:
    return p.get("primary_from") or p.get("mkv_from")


def _cmd_history() -> int:
    records = load_history()
    if not records:
        print("No history yet.")
        return 0
    print(f"{len(records)} recorded operation(s) (newest first):\n")
    for i, rec in enumerate(records):
        pairs = rec.get("pairs", [])
        rename_count = sum(1 for p in pairs if _entry_primary_to(p))
        rename_note = f"  [+{rename_count} primary rename(s)]" if rename_count else ""
        print(f"  [{i}] {rec.get('timestamp', '?')}  {rec.get('op', '?').upper()}  "
              f"{len(pairs)} file(s){rename_note}")
        preview = pairs[:3]
        for p in preview:
            print(f"        {Path(p['src']).name}  ->  {Path(p['dst']).name}")
            pt = _entry_primary_to(p)
            pf = _entry_primary_from(p)
            if pt and pf:
                print(f"          primary: {Path(pf).name}  ->  {Path(pt).name}")
        if len(pairs) > len(preview):
            print(f"        ... and {len(pairs) - len(preview)} more")
    return 0


def _cmd_undo(index: int, yes: bool) -> int:
    records = load_history()
    if not records:
        print("No history to undo.")
        return 0
    if not (0 <= index < len(records)):
        print(f"error: index {index} out of range (have {len(records)} records)", file=sys.stderr)
        return 2
    rec = records[index]
    op = rec.get("op", "?")
    pairs = rec.get("pairs", [])
    verb = "delete" if op == "copy" else "move-back"
    print(f"Will undo operation [{index}] from {rec.get('timestamp')} ({op.upper()}, {len(pairs)} file(s)):")
    for p in pairs:
        src, dst = Path(p["src"]), Path(p["dst"])
        if op == "copy":
            print(f"  delete  {dst}")
        else:
            print(f"  move    {dst}  ->  {src}")
        pt = _entry_primary_to(p)
        pf = _entry_primary_from(p)
        if pt and pf:
            print(f"  rename  {Path(pt).name}  ->  {Path(pf).name}")

    if not yes:
        try:
            answer = input(f"\nProceed with {verb} (and reverse any primary renames)? [y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nAborted.")
            return 1
        if answer not in ("y", "yes"):
            print("Aborted.")
            return 0

    succeeded, errors = undo_operation(rec)
    remove_history_pairs(index, succeeded)
    for dst, msg in errors:
        print(f"  ! failed: {dst}: {msg}", file=sys.stderr)
    print(f"\nUndone {len(succeeded)}/{len(pairs)} file(s).")
    return 0 if not errors else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Pair files between two folders by episode number, then copy/move "
            "the secondary file into the primary folder renamed to match its "
            "partner. Defaults: primary=.mkv, secondary=.ass (the original "
            "video/subtitle use case), but the extensions are configurable."
        )
    )
    parser.add_argument("mkv_dir", type=Path, nargs="?",
                        help="Primary folder (default extension: .mkv). Positional name kept for backward compat.")
    parser.add_argument("ass_dir", type=Path, nargs="?",
                        help="Secondary folder (default extension: .ass).")
    parser.add_argument(
        "--primary-ext", default=".mkv", metavar="EXT",
        help="Extension to scan for in the primary folder (default: .mkv). "
             "Examples: .mp4, .flac, .mp3.",
    )
    parser.add_argument(
        "--secondary-ext", default=".ass", metavar="EXT",
        help="Extension to scan for in the secondary folder (default: .ass). "
             "Examples: .srt, .lrc, .vtt.",
    )
    parser.add_argument(
        "--move",
        action="store_true",
        help="Move ASS files instead of copying (originals deleted from source).",
    )
    parser.add_argument(
        "-y", "--yes",
        action="store_true",
        help="Skip the confirmation prompt.",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="List recorded operations and exit.",
    )
    parser.add_argument(
        "--undo",
        type=int,
        nargs="?",
        const=0,
        metavar="INDEX",
        help="Undo a recorded operation. With no INDEX: most recent (0).",
    )
    parser.add_argument(
        "--rename",
        nargs="?",
        const="<AUTO>",
        default=None,
        metavar="TITLE",
        help="Also rename both MKV and the new ASS to '<TITLE> [EP##]'. "
             "Without a value, the title is auto-detected from the first MKV.",
    )
    args = parser.parse_args()

    if args.history:
        return _cmd_history()
    if args.undo is not None:
        return _cmd_undo(args.undo, args.yes)

    if args.mkv_dir is None or args.ass_dir is None:
        parser.error("mkv_dir and ass_dir are required unless --history or --undo is used")

    if not args.mkv_dir.is_dir():
        print(f"error: MKV folder not found: {args.mkv_dir}", file=sys.stderr)
        return 2
    if not args.ass_dir.is_dir():
        print(f"error: ASS folder not found: {args.ass_dir}", file=sys.stderr)
        return 2

    primary_ext = _norm_ext(args.primary_ext) or ".mkv"
    secondary_ext = _norm_ext(args.secondary_ext) or ".ass"

    if not any(args.mkv_dir.glob(f"*{primary_ext}")):
        print(f"No {primary_ext} files in {args.mkv_dir}")
        return 0
    if not any(args.ass_dir.glob(f"*{secondary_ext}")):
        print(f"No {secondary_ext} files in {args.ass_dir}")
        return 0

    rename_title: str | None = None
    if args.rename is not None:
        if args.rename == "<AUTO>":
            first = sorted(args.mkv_dir.glob(f"*{primary_ext}"))[0]
            rename_title = guess_title(first.stem)
            if not rename_title:
                print(f"error: could not auto-detect a title from {first.name}", file=sys.stderr)
                return 2
            print(f"Auto-detected title: {rename_title!r}")
        else:
            rename_title = args.rename

    plan, skipped, sec_unmatched = build_plan(
        args.mkv_dir, args.ass_dir,
        primary_ext=primary_ext, secondary_ext=secondary_ext,
        rename_title=rename_title,
    )

    op = "MOVE" if args.move else "COPY"
    print(f"=== Plan ({op}{', RENAME' if rename_title else ''}) ===")
    print(f"Primary   folder ({primary_ext}):   {args.mkv_dir}")
    print(f"Secondary folder ({secondary_ext}): {args.ass_dir}")
    if rename_title:
        print(f"Rename target: '{rename_title} [EP##]'")
    print()

    op_past = "moved" if args.move else "copied"
    if plan:
        print(f"{len(plan)} secondary file(s) will be {op_past}:")
        for item in plan:
            overwrite = " [OVERWRITE]" if item.dst.exists() else ""
            print(f"  {item.src.name}")
            print(f"    -> {item.dst.name}{overwrite}")
            if item.primary_rename is not None:
                print(f"    primary rename: {item.primary_rename[0].name}  ->  {item.primary_rename[1].name}")
    else:
        print("Nothing to do.")

    if skipped:
        print(f"\nSkipped {len(skipped)} primary file(s):")
        for prim, reason in skipped:
            print(f"  {prim.name}: {reason}")

    if sec_unmatched:
        print(f"\n{len(sec_unmatched)} secondary file(s) had no extractable episode number:")
        for sec in sec_unmatched:
            print(f"  {sec.name}")

    if not plan:
        return 0

    if not args.yes:
        try:
            answer = input(f"\nProceed with {op.lower()}{' + rename' if rename_title else ''}? [y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nAborted.")
            return 1
        if answer not in ("y", "yes"):
            print("Aborted.")
            return 0

    successful, errors = execute_plan(plan, move=args.move)
    for item, msg in errors:
        print(f"  ! failed: {item.src.name} -> {item.dst.name}: {msg}", file=sys.stderr)
    if successful:
        record_operation("move" if args.move else "copy", successful)
    print(f"\nDone. {len(successful)}/{len(plan)} file(s) {op_past}. "
          f"Run `python {Path(sys.argv[0]).name} --undo` to revert.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
