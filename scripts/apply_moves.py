"""按移动计划执行，默认只检查。

只用同盘改名移动：目标已存在时不覆盖——内容相同的移到 To Delete，内容不同的在文件名后加（来源文件夹）后缀。
不删除任何文件；--prune-empty 只移除这次被移空的文件夹。每一步写进移动记录，可用 undo_moves.py 回退。

用法：python -I -X utf8 apply_moves.py <计划.csv> <移动记录.csv> --archive <archive_root> [--run] [--prune-empty <待整理目录>]
"""
import argparse
import csv
import datetime
import hashlib
import os
import stat

RUNNABLE = {"移动", "重复", "损坏", "系统文件"}


def main():
    args = parse_args()
    with open(args.plan, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    todo = [r for r in rows if r["动作"] in RUNNABLE and r["目标路径"]]
    problems = check(todo, args.archive)
    print(f"计划 {len(rows)} 行：可执行 {len(todo)}，跳过（待判断或没有目标）{len(rows) - len(todo)}")
    print(f"问题 {len(problems)} 个", problems[:20])
    if problems or not args.run:
        return
    for r in todo:
        target, action = free_target(r["原路径"], r["目标路径"], r["SHA-256"], args.archive)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(r["原路径"], target)  # Windows 上目标已存在时 os.rename 会报错，不会覆盖
        log(args.log, action if r["动作"] == "移动" else r["动作"] + "，进 To Delete", r["原路径"], target, r["字节数"], r["SHA-256"])
    if args.prune_empty:
        prune(args.prune_empty, [r["原路径"] for r in todo], args.log)
    print("执行完成，记录在", args.log)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("plan")
    p.add_argument("log")
    p.add_argument("--archive", required=True)
    p.add_argument("--run", action="store_true")
    p.add_argument("--prune-empty", help="移完后，移除这个目录下被移空的文件夹（不含它本身）")
    return p.parse_args()


def check(todo, archive):
    problems, seen = [], set()
    root = os.path.normcase(os.path.abspath(archive)) + "\\"
    for r in todo:
        src, dst = r["原路径"], r["目标路径"]
        if not os.path.isfile(src):
            problems.append("源文件不存在：" + src)
        if os.path.splitdrive(src)[0].lower() != os.path.splitdrive(dst)[0].lower():
            problems.append("源文件和目标不在同一块盘上：" + src)
        if not os.path.normcase(os.path.abspath(dst)).startswith(root):
            problems.append("目标不在档案里：" + dst)
        if len(dst) > 259:
            problems.append("目标路径超过 259 个字符：" + dst)
        if os.path.normcase(src) in seen:
            problems.append("同一个文件在计划里出现了两次：" + src)
        seen.add(os.path.normcase(src))
    return problems


def free_target(src, dst, src_sha, archive):
    if not os.path.exists(dst):
        return dst, "移动文件"
    if os.path.getsize(dst) == os.path.getsize(src) and sha256(dst) == src_sha:
        rel = [p for p in os.path.relpath(src, archive).split(os.sep) if p != os.pardir]  # 待整理在档案外时 relpath 以 .. 开头，不去掉会跑出 To Delete
        return unique(os.path.join(archive, "To Delete", *rel), "重复"), "与目标内容相同，进 To Delete"
    tag = os.path.basename(os.path.dirname(src)) or "待整理"
    return unique(dst, tag), "目标有同名不同内容的文件，加后缀移动"


def unique(path, tag):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    candidate, i = f"{base}（{tag}）{ext}", 2
    while os.path.exists(candidate):
        candidate, i = f"{base}（{tag}{i}）{ext}", i + 1
    return candidate


def prune(root, moved, log_path):
    """只看这次移走的文件所在的文件夹及其上级；原本就空着的文件夹不动。"""
    root = os.path.abspath(root)
    candidates = set()
    for src in moved:
        d = os.path.dirname(os.path.abspath(src))
        while os.path.normcase(d).startswith(os.path.normcase(root) + "\\"):
            candidates.add(d)
            d = os.path.dirname(d)
    for d in sorted(candidates, key=len, reverse=True):
        if os.path.isdir(d) and not os.listdir(d):
            os.chmod(d, stat.S_IWRITE)  # 从光盘或旧系统拷来的文件夹常带只读属性，Windows 上带着它删不掉
            os.rmdir(d)
            log(log_path, "移除已移空的文件夹", d, "", 0, "")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def log(path, action, src, dst, size, digest):
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["时间", "操作", "原路径", "新路径", "字节数", "SHA-256"])
        w.writerow([datetime.datetime.now().isoformat(timespec="seconds"), action, src, dst, size, digest])
        fh.flush()
        os.fsync(fh.fileno())


if __name__ == "__main__":
    main()
