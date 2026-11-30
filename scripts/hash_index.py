"""给一个目录树建 SHA-256 索引，供查重用。

文件名、大小、修改时间都和旧索引里某一条相同的，直接沿用旧的 SHA-256（同盘移动不会改这三项），
其余的重新计算。--seed 给出移动记录时，刚移进来的文件沿用记录里的 SHA-256，也不用重算。
索引里的路径相对 <目录>。

用法：python -I -X utf8 hash_index.py <目录> <索引.csv> [--exclude 相对路径 ...] [--seed 移动记录.csv ...]
"""
import argparse
import csv
import hashlib
import os
import time


def main():
    args = parse_args()
    old = load(args.index)
    old.update(seeds(args.seed))
    rows, reused, last = [], 0, time.time()
    for full, rel in walk(args.root, args.exclude):
        st = os.stat(full)
        digest = old.get((os.path.basename(rel).lower(), st.st_size, st.st_mtime_ns))
        if digest:
            reused += 1
        else:
            digest = sha256(full)
        rows.append([rel, st.st_size, st.st_mtime_ns, digest])
        if time.time() - last > 15:
            print(f"已处理 {len(rows)} 个文件", flush=True)
            last = time.time()
    save(args.index, rows)
    print(f"完成：{len(rows)} 个文件，沿用旧值 {reused} 个，新算 {len(rows) - reused} 个")


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("index")
    p.add_argument("--exclude", nargs="*", default=[], help="相对 <目录> 的子目录，整棵跳过")
    p.add_argument("--seed", nargs="*", default=[], help="apply_moves.py 写的移动记录，其中的 SHA-256 直接沿用")
    return p.parse_args()


def seeds(logs):
    """移动记录里每个还在新位置、大小没变的文件，按（文件名, 大小, 修改时间）记下它的 SHA-256。"""
    known = {}
    for path in logs:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                dst = r.get("新路径") or ""
                if r.get("SHA-256") and os.path.isfile(dst) and os.path.getsize(dst) == int(r["字节数"]):
                    st = os.stat(dst)
                    known[(os.path.basename(dst).lower(), st.st_size, st.st_mtime_ns)] = r["SHA-256"]
    return known


def walk(root, excludes):
    skip = {os.path.normcase(os.path.normpath(e)) for e in excludes}
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        dirnames[:] = [d for d in dirnames if os.path.normcase(os.path.normpath(os.path.join(rel_dir, d))) not in skip]
        for f in filenames:
            yield os.path.join(dirpath, f), os.path.normpath(os.path.join(rel_dir, f))


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return {(os.path.basename(r["相对路径"]).lower(), int(r["字节数"]), int(r["修改时间"])): r["SHA-256"]
                for r in csv.DictReader(fh)}


def save(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["相对路径", "字节数", "修改时间", "SHA-256"])
        w.writerows(rows)
    os.replace(tmp, path)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


if __name__ == "__main__":
    main()
