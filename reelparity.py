"""Check one camera folder against one or more backups, read-only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def inventory(root):
    files = {}
    def visit(folder):
        for path in folder.iterdir():
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                visit(path)
            elif stat.S_ISREG(info.st_mode):
                files[path.relative_to(root).as_posix()] = signature(info)
            else:
                raise ValueError(f"Unsupported link or special file: {path}")
    visit(root)
    return files


def digest(path, expected):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        if signature(os.fstat(stream.fileno())) != expected:
            raise ValueError(f"File changed before reading: {path}")
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
        if signature(os.fstat(stream.fileno())) != expected:
            raise ValueError(f"File changed during reading: {path}")
    return h.hexdigest()


def verify(paths, progress=False):
    roots = [Path(p).resolve(strict=True) for p in paths]
    if len(roots) < 2:
        raise ValueError("Choose a source and at least one backup")
    for i, root in enumerate(roots):
        for other in roots[:i]:
            if root.samefile(other) or root in other.parents or other in root.parents:
                raise ValueError("Use separate, non-overlapping folders")
    trees = [inventory(r) for r in roots]
    source = trees[0]
    if not source:
        raise ValueError("Empty source")
    results = []
    for tree in trees[1:]:
        results.append(dict(matched=0, issues=[], extra=sorted(tree.keys() - source.keys())))
    for n, name in enumerate(sorted(source), 1):
        if progress:
            print(f"[{n}/{len(source)}] {name!r}", file=sys.stderr)
        original = source[name]
        checksum = digest(roots[0] / name, original)
        seen = {original[:2]}
        for root, tree, result in zip(roots[1:], trees[1:], results):
            copy = tree.get(name)
            if copy is None:
                reason = "missing"
            elif copy[:2] in seen:
                reason = "shared-file"
            elif copy[2] != original[2]:
                reason = "size"
            elif digest(root / name, copy) != checksum:
                reason = "content"
            else:
                seen.add(copy[:2])
                result["matched"] += 1
                continue
            result["issues"].append(dict(path=name, reason=reason))
    for root, tree in zip(roots, trees):
        if inventory(root) != tree:
            raise ValueError(f"Folder changed during verification: {root}")
    return dict(files=len(source), bytes=sum(s[2] for s in source.values()),
                backups=results, ok=all(not item["issues"] for item in results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("backups", nargs="+")
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    args = parser.parse_args()
    try:
        report = verify([args.source, *args.backups], progress=sys.stderr.isatty())
    except (OSError, ValueError, RecursionError) as error:
        print(f"INCOMPLETE — {error!r}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("INCOMPLETE — interrupted", file=sys.stderr)
        return 130
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for index, item in enumerate(report["backups"], 1):
            print(f"Backup {index} {args.backups[index-1]!r} — "
                  f"{item['matched']}/{report['files']} matched")
            for issue in item["issues"]:
                print(f"  {issue['reason']:12} {issue['path']!r}")
            for name in item["extra"]:
                print(f"  extra        {name!r}")
        print("MATCH" if report["ok"] else "MISMATCH")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
