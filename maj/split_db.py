"""Split the master database files into what the page needs at opening and what only search needs.

  python3 split_db.py DIR

DIR/animes.json -> DIR/animes-core.json (rows without other names and script-only fields)
                 + DIR/animes-names.json (the other names of each row, same order; 0 when none)
Same for DIR/mangas.json. animes.json / mangas.json stay the master files the scripts edit.
"""
import json, os, sys

DROP = {"s", "h", "y", "y2", "on", "al"}   # s goes to the names file; the rest is only used by the scripts


def split(dirpath, base):
    src = os.path.join(dirpath, base + ".json")
    if not os.path.exists(src):
        return None
    rows = json.load(open(src, encoding="utf-8"))
    core = [{k: v for k, v in r.items() if k not in DROP} for r in rows]
    names = [r.get("s") or 0 for r in rows]
    for name, obj in ((base + "-core.json", core), (base + "-names.json", names)):
        tmp = os.path.join(dirpath, name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, os.path.join(dirpath, name))
    return len(rows)


def main(dirpath):
    out = {b: split(dirpath, b) for b in ("animes", "mangas")}
    print("split_db:", ", ".join(f"{b} {n} rows" for b, n in out.items() if n is not None))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
