"""给待整理目录生成移动计划，不移动任何文件。

照片、视频、截图、微信图片、实况照片、手机 RAW 按归档规则自动定去向；
和档案索引里内容相同的、待整理内部重复的、打不开的图片、系统文件都指向 To Delete；
其余文件标“待判断”，由人工或 Agent 按规则填目标路径。

用法：python -I -X utf8 plan_moves.py --inbox <待整理目录> --archive <archive_root> --index <档案索引.csv> --out <计划.csv>
        [--folder-rule "待整理里的子目录=相对档案的目标目录" ...] [--keep-group "子目录=目标目录" ...] [--doc-rule ...]
        [--reuse-plan <上一版计划.csv>]
"""
import argparse
import collections
import csv
import datetime
import hashlib
import os
import re

from PIL import Image, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = None  # 只读文件头、不解码；默认上限会把几亿像素的大图（如月面地图）当成攻击直接报错
LIBRARY = "01_Album\\Library"
PHOTO = {".jpg", ".jpeg", ".heic", ".heif", ".tif", ".tiff", ".webp"}
VIDEO = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".3gp", ".wmv"}
SCREEN = {".png", ".gif"}
CAMERA_RAW = {".nef", ".arw", ".cr2", ".cr3", ".raf", ".orf", ".rw2"}
SYSTEM = {"thumbs.db", "desktop.ini", ".ds_store", ".nomedia"}
JUNK = {".lnk": "快捷方式", ".downloading": "没下载完的文件", ".crdownload": "没下载完的文件", ".td": "没下载完的文件"}
DOCS = {".doc", ".docx", ".pdf", ".ppt", ".pptx", ".xls", ".xlsx", ".csv", ".txt", ".rtf", ".wps", ".xmind", ".emmx"}
WECHAT_DIR = re.compile(r"weixin|wechat|微信", re.I)
SCREEN_DIR = re.compile(r"screenshot|截图|截屏", re.I)
# 13 位毫秒时间戳后面紧跟字母或数字的不算（如 1543320611190cdb34524484.mp4 这类编号）
WECHAT_NAME = re.compile(r"^(?:mmexport|wx_camera_|microMsg\.)?1[3-7]\d{11}(?![0-9A-Za-z])|^微信图片_\d{8}|^WeChatImage\d{18}")
SCREEN_NAME = re.compile(r"^(?:screenshot|屏幕截图|截屏)", re.I)
NAME_YEAR = [r"^(\d{4})-\d{2}-\d{2} \d{6}", r"^(?:IMG|VID|SVID|PANO|MVIMG|B612Kaji)_(\d{4})\d{4}_",
             r"^(?:IMG|VID)(\d{4})\d{10}(?!\d)", r"^retouch_(\d{4})\d{4}",
             r"^Screenshot_(\d{4})-?\d{2}-?\d{2}", r"^april_(\d{4})-\d{2}-\d{2}", r"^pixlr_(\d{4})\d{4}",
             r"^New Doc (\d{4})-\d{2}-\d{2}", r"^微信图片_(\d{4})\d{4}"]


def main():
    args = parse_args()
    index = load_index(args.index)
    known = load_known(args.reuse_plan)
    rules = group_rules(args.folder_rule, args.keep_group, args.doc_rule)
    seen, rows = set(), []
    for full in sorted(walk(args.inbox)):
        size = os.path.getsize(full)
        digest = known.get((full, size)) or sha256(full)
        action, target, basis = decide(full, digest, index, seen, args, rules)
        seen.add(digest)
        if target and len(target) > 259:
            basis += "；目标路径超过 259 个字符，需要缩短"
        rows.append([full, target, action, basis, size, digest])
    save(args.out, rows)
    summarize(rows, args.archive)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--inbox", required=True)
    p.add_argument("--archive", required=True)
    p.add_argument("--index", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--folder-rule", action="append", default=[], help="待整理里的子目录=相对档案的目标目录")
    p.add_argument("--keep-group", action="append", default=[],
                   help="待整理里的子目录=相对档案的目标目录；整组原样移过去，组内不查重、不查损坏")
    p.add_argument("--doc-rule", action="append", default=[],
                   help="待整理里的子目录=相对档案的目标目录；只管其中的文档（Word、PDF、PPT、表格、文本），其余文件按别的规则")
    p.add_argument("--reuse-plan", help="上一版计划：路径和大小都没变的文件沿用其中的 SHA-256，不重算")
    return p.parse_args()


def decide(full, digest, index, seen, args, rules):
    """返回（动作, 目标路径, 依据）。先挑出系统文件和整组保留的，再查重和损坏，再看整组归档，最后按文件类型和名字定去向。"""
    rel = os.path.relpath(full, args.inbox)
    name, ext = os.path.basename(full), os.path.splitext(full)[1].lower()
    in_archive = os.path.normcase(full).startswith(os.path.normcase(args.archive) + "\\")
    keep_rel = os.path.relpath(full, args.archive) if in_archive else os.path.join(os.path.basename(args.inbox), rel)
    trash = os.path.join(args.archive, "To Delete", keep_rel)
    if name.lower() in SYSTEM or name.startswith("._"):  # ._ 开头的是 macOS 在非苹果格式的盘上留下的资源文件
        return "系统文件", trash, "系统生成的文件"
    if ext in JUNK:
        return "系统文件", trash, JUNK[ext]
    if name.startswith("~$"):  # Word、PPT 打开文件时在旁边生成的临时文件
        return "系统文件", trash, "Office 临时文件"
    rule = next((r for r in rules if covers(r[0], rel) and (r[2] != "doc" or ext in DOCS)), None)
    if rule and rule[2] == "keep":
        same = ("（与档案中 " + index[digest] + " 内容相同）" if digest in index
                else "（与待整理里先出现的文件内容相同）" if digest in seen else "")
        return "移动", group_target(args, rule, rel), "整组保留：" + rule[0] + same
    if digest in index:
        return "重复", trash, "与档案中 " + index[digest] + " 内容相同"
    if digest in seen:
        return "重复", trash, "与待整理里先出现的同内容文件重复"
    if ext in PHOTO | SCREEN and is_broken(full, ext):
        return "损坏", os.path.join(args.archive, "To Delete", "损坏文件", keep_rel), "图片打不开"
    if rule:
        return "移动", group_target(args, rule, rel), ("文档归档：" if rule[2] == "doc" else "整组归档：") + rule[0]
    if name.startswith(".trashed-"):
        return "待判断", "", "手机回收站里的文件（在手机上删过）"
    folders = os.path.dirname(rel)
    if ext == ".livp":
        return "移动", library(args, "Live Photos", name), "实况照片"
    if (WECHAT_DIR.search(folders) or WECHAT_NAME.match(name)) and ext in PHOTO | VIDEO | SCREEN:
        year, how = wechat_year(full, name, ext)
        return "移动", library(args, "WeChat\\" + (year or "Undated"), name), "微信：" + how
    if ext in SCREEN or SCREEN_NAME.match(name) or (SCREEN_DIR.search(folders) and ext in PHOTO):
        return "移动", library(args, "Screenshots", name), "截图"
    if ext == ".dng":
        return "移动", library(args, "Photos\\RAW", name), "手机 RAW"
    if ext in VIDEO:
        return "移动", library(args, "Videos", name), "视频"
    if ext in PHOTO:
        year, how = photo_year(full, name, ext)
        return "移动", library(args, "Photos\\" + bucket(year), name), how
    if ext in CAMERA_RAW:
        return "待判断", "", "相机 RAW，多半属于某次拍摄，整组放 Camera"
    return "待判断", "", "需按规则判断：" + (ext or "无扩展名")


def group_rules(folder_rules, keep_groups, doc_rules):
    """（子目录, 目标, 类型），子目录越长越靠前，同一子目录里文档规则在前：规则嵌套时，越具体的越优先。"""
    rules = [(*r.split("=", 1), kind) for kind, given in (("folder", folder_rules), ("keep", keep_groups), ("doc", doc_rules))
             for r in given]
    return sorted(((os.path.normpath(sub), dest, kind) for sub, dest, kind in rules),
                  key=lambda r: (-len(r[0]), r[2] != "doc"))


def covers(sub, rel):
    """规则的“子目录”是 rel 本身（单个文件的规则）或它的上级文件夹。"""
    sub, rel = os.path.normcase(sub), os.path.normcase(rel)
    return rel == sub or rel.startswith(sub + "\\")


def group_target(args, rule, rel):
    sub, dest, _ = rule
    inner = os.path.basename(rel) if os.path.normcase(rel) == os.path.normcase(sub) else os.path.relpath(rel, sub)
    return os.path.join(args.archive, dest, inner)


def library(args, sub, name):
    return os.path.join(args.archive, LIBRARY, sub, name)


def bucket(year):
    if not year:
        return "Undated"
    return "Before 2015" if year < "2015" else year


def photo_year(full, name, ext):
    year = exif_year(full, ext)
    if year:
        return year, "EXIF " + year
    year = name_year(name)
    return (year, "文件名 " + year) if year else ("", "没有拍摄时间，文件名里也没有日期")


def wechat_year(full, name, ext):
    year = name_year(name)
    if year:
        return year, "文件名时间 " + year
    year = exif_year(full, ext) if ext in PHOTO else ""
    return (year, "EXIF " + year) if year else ("", "没有日期")


def name_year(name):
    for pat in NAME_YEAR:
        m = re.match(pat, name, re.I)
        if m:
            return plausible(m.group(1))
    m = re.match(r"^(?:mmexport|wx_camera_|microMsg\.)?(1[3-7]\d{11})(?![0-9A-Za-z])", name)
    if m:
        return plausible(datetime.datetime.fromtimestamp(int(m.group(1)) / 1000).strftime("%Y"))
    m = re.match(r"^WeChatImage(\d{18})", name)  # Windows Phone 版微信：.NET 的 Ticks，从公元 1 年起的 100 纳秒数
    if m:
        return plausible((datetime.datetime(1, 1, 1) + datetime.timedelta(microseconds=int(m.group(1)) // 10)).strftime("%Y"))
    m = re.match(r"^P(\d)\d{4}-\d{6}", name)  # 2017 年华为手机的命名，只有年份的末位
    return plausible("201" + m.group(1)) if m else ""


def exif_year(full, ext):
    if ext in (".heic", ".heif"):
        return ""  # Pillow 读不了 HEIC 的 EXIF，交给文件名
    with Image.open(full) as img:
        exif = img.getexif()
        stamp = str(exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132) or "")
    return plausible(stamp[:4]) if re.match(r"\d{4}:", stamp) else ""


def plausible(year):
    return year if "1990" <= year <= str(datetime.date.today().year + 1) else ""


def is_broken(full, ext):
    if ext in (".heic", ".heif"):
        with open(full, "rb") as fh:
            return fh.read(12)[4:8] != b"ftyp"
    try:
        with Image.open(full) as img:
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return True
    return False


def walk(root):
    for dirpath, _, files in os.walk(root):
        for f in files:
            yield os.path.join(dirpath, f)


def load_index(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        index = {}
        for r in csv.DictReader(fh):
            index.setdefault(r["SHA-256"], r["相对路径"])
        return index


def load_known(path):
    if not path:
        return {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return {(r["原路径"], int(r["字节数"])): r["SHA-256"] for r in csv.DictReader(fh)}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def save(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["原路径", "目标路径", "动作", "依据", "字节数", "SHA-256"])
        w.writerows(rows)


def summarize(rows, archive):
    actions = collections.Counter(r[2] for r in rows)
    dest = collections.Counter(os.path.relpath(os.path.dirname(r[1]), archive) for r in rows if r[2] == "移动")
    print(f"共 {len(rows)} 个文件：", dict(actions))
    for d, n in sorted(dest.items()):
        print(f"  {d}\t{n}")
    pending = [r for r in rows if r[2] == "待判断"]
    if pending:
        print("待判断的前 10 个：", [os.path.basename(r[0]) for r in pending[:10]])
    long_paths = sum(1 for r in rows if "超过 259" in r[3])
    if long_paths:
        print("目标路径过长的：", long_paths)


if __name__ == "__main__":
    main()
