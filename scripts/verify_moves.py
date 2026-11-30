"""按移动记录核对：每个文件都在新位置，大小和 SHA-256 与记录一致，原位置已经没有这个文件。

用法：python -I -X utf8 verify_moves.py <移动记录.csv> [--no-hash]
全部通过时退出码为 0，否则为 1。
"""
import argparse
import csv
import hashlib
import os
import sys


def main():
    args = parse_args()
    with open(args.log, encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["新路径"]]
    bad = [f"{problem}：{r['新路径']}" for r in rows if (problem := check(r, not args.no_hash))]
    print(f"记录 {len(rows)} 条：通过 {len(rows) - len(bad)}，不通过 {len(bad)}")
    for b in bad[:30]:
        print("  ", b)
    sys.exit(1 if bad else 0)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("log")
    p.add_argument("--no-hash", action="store_true", help="只核对是否存在和大小，不重算 SHA-256")
    return p.parse_args()


def check(r, with_hash):
    dst = r["新路径"]
    if not os.path.isfile(dst):
        return "新位置没有文件"
    if os.path.getsize(dst) != int(r["字节数"]):
        return "大小不符"
    if with_hash and r["SHA-256"] and sha256(dst) != r["SHA-256"]:
        return "SHA-256 不符"
    if os.path.exists(r["原路径"]) and os.path.normcase(r["原路径"]) != os.path.normcase(dst):
        return "原位置又出现了同名文件"
    return ""


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


if __name__ == "__main__":
    main()
