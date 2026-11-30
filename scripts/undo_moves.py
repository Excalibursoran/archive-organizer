"""按移动记录把文件倒序移回原位，默认只检查，加 --run 才执行。回退过程另写一份“回退记录”。

用法：python -I -X utf8 undo_moves.py <移动记录.csv> [--run]
"""
import argparse
import csv
import datetime
import os


def main():
    args = parse_args()
    with open(args.log, encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["新路径"]]
    rows.reverse()
    problems = [f"新位置没有文件：{r['新路径']}" for r in rows if not os.path.isfile(r["新路径"])]
    problems += [f"原位置已被占用：{r['原路径']}" for r in rows if os.path.exists(r["原路径"])]
    print(f"要移回 {len(rows)} 个；问题 {len(problems)} 个", problems[:20])
    if problems or not args.run:
        return
    undo_log = os.path.splitext(args.log)[0] + "-回退记录.csv"
    for r in rows:
        os.makedirs(os.path.dirname(r["原路径"]), exist_ok=True)
        os.rename(r["新路径"], r["原路径"])  # 原位置已存在时会报错，不会覆盖
        write_log(undo_log, r["新路径"], r["原路径"])
    print("回退完成，记录在", undo_log)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("log")
    p.add_argument("--run", action="store_true")
    return p.parse_args()


def write_log(path, src, dst):
    new = not os.path.exists(path)
    with open(path, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["时间", "原路径", "新路径"])
        w.writerow([datetime.datetime.now().isoformat(timespec="seconds"), src, dst])
        fh.flush()
        os.fsync(fh.fileno())


if __name__ == "__main__":
    main()
