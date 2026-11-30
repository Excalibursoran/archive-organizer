r"""自测：在系统临时目录里造一套假档案，把建索引、计划、执行、核对、更新索引、回退整套流程跑一遍，逐项检查结果。

改了 scripts 里的脚本后运行：python -I -X utf8 tests\run_test.py
最后一行是“全部通过”才算没改坏。不会碰真实档案目录。
"""
import csv
import hashlib
import io
import os
import shutil
import stat
import subprocess
import sys
import tempfile

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
HERE = tempfile.mkdtemp(prefix="archive-organizer-test-")
SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
PY = sys.executable
A = os.path.join(HERE, "Archive")
INBOX = os.path.join(A, "01_Album", "待整理")
REC = os.path.join(HERE, "records")
failures = []


def jpeg(path, year=None, color=(10, 20, 30)):
    img = Image.new("RGB", (16, 16), color)
    exif = Image.Exif()
    if year:
        exif.get_ifd(0x8769)[0x9003] = f"{year}:05:01 10:00:00"
        exif[0x0132] = f"{year}:05:01 10:00:00"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, "JPEG", exif=exif)


def raw(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def build():
    shutil.rmtree(A, ignore_errors=True)
    shutil.rmtree(REC, ignore_errors=True)
    jpeg(os.path.join(A, "01_Album", "Library", "Photos", "2021", "existing.jpg"), 2021, (1, 1, 1))
    jpeg(os.path.join(A, "01_Album", "Library", "Photos", "2019", "IMG_20190505_101010.jpg"), 2019, (2, 2, 2))
    os.makedirs(os.path.join(A, "To Delete"))
    shutil.copy2(os.path.join(A, "01_Album", "Library", "Photos", "2021", "existing.jpg"), os.path.join(INBOX, "DCIM", "copy_of_existing.jpg")) if os.makedirs(os.path.join(INBOX, "DCIM"), exist_ok=True) is None else None
    jpeg(os.path.join(INBOX, "DCIM", "new2022.jpg"), 2022, (3, 3, 3))
    shutil.copy2(os.path.join(INBOX, "DCIM", "new2022.jpg"), os.path.join(INBOX, "DCIM", "dup_of_new2022.jpg"))
    jpeg(os.path.join(INBOX, "DCIM", "IMG_20190505_101010.jpg"), None, (4, 4, 4))
    raw(os.path.join(INBOX, "DCIM", "2020-01-02 030405.heic"), b"\x00\x00\x00\x18ftypheic" + os.urandom(64))
    raw(os.path.join(INBOX, "DCIM", "broken.jpg"), os.urandom(500))
    raw(os.path.join(INBOX, "DCIM", "raw_shot.dng"), os.urandom(300))
    Image.new("RGB", (8, 8), (5, 5, 5)).save(os.path.join(INBOX, "DCIM", "c.png"))
    raw(os.path.join(INBOX, "DCIM", ".DS_Store"), b"junk")
    raw(os.path.join(INBOX, "DCIM", "DSC_0001.NEF"), os.urandom(400))
    jpeg(os.path.join(INBOX, "WeiXin", "mmexport1559645803045.jpg"), None, (6, 6, 6))
    jpeg(os.path.join(INBOX, "WeiXin", "random_pic.jpg"), 2018, (7, 7, 7))
    jpeg(os.path.join(INBOX, "Screenshots", "Screenshot_20180924-211202.jpg"), None, (8, 8, 8))
    raw(os.path.join(INBOX, "livp", "x.livp"), b"PK\x03\x04" + os.urandom(100))
    raw(os.path.join(INBOX, "视频", "v.mp4"), os.urandom(700))
    raw(os.path.join(INBOX, "个人成果", "证书.pdf"), b"%PDF-1.4" + os.urandom(50))
    jpeg(os.path.join(INBOX, "活动2026", "a.jpg"), 2026, (9, 9, 9))
    jpeg(os.path.join(INBOX, "活动2026", "sub", "b.jpg"), 2026, (10, 10, 10))
    raw(os.path.join(INBOX, "DCIM", ".nomedia"), b"")
    jpeg(os.path.join(INBOX, "DCIM", "WeChatImage635704070984121406.jpg"), None, (11, 11, 11))
    jpeg(os.path.join(INBOX, "photo", "microMsg.1443644609062.jpg"), None, (12, 12, 12))
    jpeg(os.path.join(INBOX, "photo", "retouch_2023031222011959.jpg"), None, (13, 13, 13))
    raw(os.path.join(INBOX, "photo", "2023", "IMG20230312135223.heic"), b"\x00\x00\x00\x18ftypheic" + os.urandom(64))
    raw(os.path.join(INBOX, "photo", "2023", ".trashed-1681222065-IMG20230312135223.heic"), b"\x00\x00\x00\x18ftypheic" + os.urandom(64))
    raw(os.path.join(INBOX, "视频", "1543320611190cdb34524484.mp4"), os.urandom(600))
    raw(os.path.join(INBOX, "视频", "._v.mp4"), b"\x00\x05\x16\x07" + bytes(4092))
    os.makedirs(os.path.join(INBOX, "工程X", "lib"))
    shutil.copy2(os.path.join(A, "01_Album", "Library", "Photos", "2021", "existing.jpg"),
                 os.path.join(INBOX, "工程X", "lib", "logo.jpg"))  # 和档案里的同内容，整组保留时也留下
    raw(os.path.join(INBOX, "工程X", "main.c"), b"int main(void) { return 0; }")
    raw(os.path.join(INBOX, "工程X", "scan.tif"), os.urandom(300))  # Pillow 打不开，整组保留时不当损坏
    raw(os.path.join(INBOX, "工程X", "Thumbs.db"), b"thumbs")
    raw(os.path.join(INBOX, "工程X", "副本", "main.c"), b"int main(void) { return 0; }")
    raw(os.path.join(INBOX, "项目Y", "计划书.docx"), b"PK\x03\x04" + os.urandom(80))
    raw(os.path.join(INBOX, "项目Y", "演示.mp4"), os.urandom(500))
    raw(os.path.join(INBOX, "项目Y", "~$计划书.docx"), b"owner")
    raw(os.path.join(INBOX, "下载", "网易有道翻译.lnk"), b"L\x00\x00\x00" + os.urandom(40))
    raw(os.path.join(INBOX, "下载", "Desktop.7z.qk.downloading"), os.urandom(200))
    raw(os.path.join(INBOX, "下载", "歌.mp3"), os.urandom(300))
    raw(os.path.join(INBOX, "项目Y", "简历.docx"), b"PK\x03\x04" + os.urandom(90))
    os.chmod(os.path.join(INBOX, "下载"), stat.S_IREAD)  # 只读文件夹，移空后也要能清掉
    os.makedirs(os.path.join(INBOX, "空目录保留"))


def run(*args, expect_ok=True):
    r = subprocess.run([PY, "-I", "-X", "utf8", *args], capture_output=True, text=True, encoding="utf-8")
    print(r.stdout.strip())
    if r.stderr.strip():
        print("stderr:", r.stderr.strip()[:800])
    if expect_ok and r.returncode != 0:
        failures.append(f"{os.path.basename(args[0])} 退出码 {r.returncode}")
    return r


def snapshot(root):
    out = {}
    for d, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, root)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


def write_plan(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def expect(cond, text):
    print(("  通过 " if cond else "  失败 ") + text)
    if not cond:
        failures.append(text)


build()
before = snapshot(A)
index = os.path.join(REC, "档案索引.csv")
plan = os.path.join(REC, "计划.csv")
movelog = os.path.join(REC, "移动记录.csv")

print("== 1 建索引")
run(os.path.join(SCRIPTS, "hash_index.py"), A, index, "--exclude", "01_Album\\待整理", "To Delete")
idx = list(csv.DictReader(open(index, encoding="utf-8-sig")))
expect(len(idx) == 2, f"索引只含档案里原有的 2 个文件（实际 {len(idx)}）")

print("== 2 生成计划")
RULES = ["--folder-rule", "活动2026=01_Album\\Events\\20260412 春游",
         "--keep-group", "工程X=05_Documents\\School\\工程X",
         "--keep-group", "工程X\\副本=To Delete\\01_Album\\待整理\\工程X\\副本",
         "--folder-rule", "项目Y=02_Clubs & Projects\\Projects\\项目Y",
         "--doc-rule", "项目Y=05_Documents\\Projects\\项目Y",
         "--folder-rule", "下载\\歌.mp3=06_Reference\\Music",  # 单个文件的规则
         "--folder-rule", "项目Y\\简历.docx=05_Documents\\Personal"]  # 比上面项目Y的文档规则更具体
run(os.path.join(SCRIPTS, "plan_moves.py"), "--inbox", INBOX, "--archive", A, "--index", index, "--out", plan, *RULES)
rows = {os.path.relpath(r["原路径"], INBOX): r for r in csv.DictReader(open(plan, encoding="utf-8-sig"))}
lib = os.path.join(A, "01_Album", "Library")
cases = {
    "DCIM\\copy_of_existing.jpg": ("重复", os.path.join(A, "To Delete", "01_Album", "待整理", "DCIM", "copy_of_existing.jpg")),
    "DCIM\\dup_of_new2022.jpg": ("移动", os.path.join(lib, "Photos", "2022", "dup_of_new2022.jpg")),
    "DCIM\\new2022.jpg": ("重复", os.path.join(A, "To Delete", "01_Album", "待整理", "DCIM", "new2022.jpg")),
    "DCIM\\IMG_20190505_101010.jpg": ("移动", os.path.join(lib, "Photos", "2019", "IMG_20190505_101010.jpg")),
    "DCIM\\2020-01-02 030405.heic": ("移动", os.path.join(lib, "Photos", "2020", "2020-01-02 030405.heic")),
    "DCIM\\broken.jpg": ("损坏", os.path.join(A, "To Delete", "损坏文件", "01_Album", "待整理", "DCIM", "broken.jpg")),
    "DCIM\\raw_shot.dng": ("移动", os.path.join(lib, "Photos", "RAW", "raw_shot.dng")),
    "DCIM\\c.png": ("移动", os.path.join(lib, "Screenshots", "c.png")),
    "DCIM\\.DS_Store": ("系统文件", os.path.join(A, "To Delete", "01_Album", "待整理", "DCIM", ".DS_Store")),
    "DCIM\\DSC_0001.NEF": ("待判断", ""),
    "WeiXin\\mmexport1559645803045.jpg": ("移动", os.path.join(lib, "WeChat", "2019", "mmexport1559645803045.jpg")),
    "WeiXin\\random_pic.jpg": ("移动", os.path.join(lib, "WeChat", "2018", "random_pic.jpg")),
    "Screenshots\\Screenshot_20180924-211202.jpg": ("移动", os.path.join(lib, "Screenshots", "Screenshot_20180924-211202.jpg")),
    "livp\\x.livp": ("移动", os.path.join(lib, "Live Photos", "x.livp")),
    "视频\\v.mp4": ("移动", os.path.join(lib, "Videos", "v.mp4")),
    "个人成果\\证书.pdf": ("待判断", ""),
    "活动2026\\a.jpg": ("移动", os.path.join(A, "01_Album", "Events", "20260412 春游", "a.jpg")),
    "活动2026\\sub\\b.jpg": ("移动", os.path.join(A, "01_Album", "Events", "20260412 春游", "sub", "b.jpg")),
    "DCIM\\.nomedia": ("系统文件", os.path.join(A, "To Delete", "01_Album", "待整理", "DCIM", ".nomedia")),
    "DCIM\\WeChatImage635704070984121406.jpg": ("移动", os.path.join(lib, "WeChat", "2015", "WeChatImage635704070984121406.jpg")),
    "photo\\microMsg.1443644609062.jpg": ("移动", os.path.join(lib, "WeChat", "2015", "microMsg.1443644609062.jpg")),
    "photo\\retouch_2023031222011959.jpg": ("移动", os.path.join(lib, "Photos", "2023", "retouch_2023031222011959.jpg")),
    "photo\\2023\\IMG20230312135223.heic": ("移动", os.path.join(lib, "Photos", "2023", "IMG20230312135223.heic")),
    "photo\\2023\\.trashed-1681222065-IMG20230312135223.heic": ("待判断", ""),
    "视频\\1543320611190cdb34524484.mp4": ("移动", os.path.join(lib, "Videos", "1543320611190cdb34524484.mp4")),
    "视频\\._v.mp4": ("系统文件", os.path.join(A, "To Delete", "01_Album", "待整理", "视频", "._v.mp4")),
    "工程X\\lib\\logo.jpg": ("移动", os.path.join(A, "05_Documents", "School", "工程X", "lib", "logo.jpg")),
    "工程X\\main.c": ("移动", os.path.join(A, "05_Documents", "School", "工程X", "main.c")),
    "工程X\\scan.tif": ("移动", os.path.join(A, "05_Documents", "School", "工程X", "scan.tif")),
    "工程X\\Thumbs.db": ("系统文件", os.path.join(A, "To Delete", "01_Album", "待整理", "工程X", "Thumbs.db")),
    "工程X\\副本\\main.c": ("移动", os.path.join(A, "To Delete", "01_Album", "待整理", "工程X", "副本", "main.c")),
    "项目Y\\计划书.docx": ("移动", os.path.join(A, "05_Documents", "Projects", "项目Y", "计划书.docx")),
    "项目Y\\演示.mp4": ("移动", os.path.join(A, "02_Clubs & Projects", "Projects", "项目Y", "演示.mp4")),
    "项目Y\\~$计划书.docx": ("系统文件", os.path.join(A, "To Delete", "01_Album", "待整理", "项目Y", "~$计划书.docx")),
    "下载\\网易有道翻译.lnk": ("系统文件", os.path.join(A, "To Delete", "01_Album", "待整理", "下载", "网易有道翻译.lnk")),
    "下载\\Desktop.7z.qk.downloading": ("系统文件", os.path.join(A, "To Delete", "01_Album", "待整理", "下载", "Desktop.7z.qk.downloading")),
    "下载\\歌.mp3": ("移动", os.path.join(A, "06_Reference", "Music", "歌.mp3")),
    "项目Y\\简历.docx": ("移动", os.path.join(A, "05_Documents", "Personal", "简历.docx")),
}
expect(set(rows) == set(cases), f"计划覆盖待整理里的全部 {len(cases)} 个文件（实际 {len(rows)}）")
for rel, (action, target) in cases.items():
    r = rows.get(rel, {"动作": "缺失", "目标路径": ""})
    expect(r["动作"] == action and r["目标路径"] == target, f"{rel} → {action} {os.path.relpath(target, A) if target else ''}（实际 {r['动作']} {os.path.relpath(r['目标路径'], A) if r['目标路径'] else ''}）")

print("== 2b 沿用上一版的 SHA-256 重新生成")
plan_rows = list(csv.DictReader(open(plan, encoding="utf-8-sig")))
for r in plan_rows:
    if r["原路径"] == os.path.join(INBOX, "视频", "v.mp4"):
        r["SHA-256"] = "0" * 64  # 假值：新计划里还是这个值，说明沿用了上一版、没有重算
previous, regenerated = os.path.join(REC, "上一版计划.csv"), os.path.join(REC, "重新生成的计划.csv")
write_plan(previous, plan_rows)
run(os.path.join(SCRIPTS, "plan_moves.py"), "--inbox", INBOX, "--archive", A, "--index", index, "--out", regenerated,
    *RULES, "--reuse-plan", previous)
expect(list(csv.DictReader(open(regenerated, encoding="utf-8-sig"))) == plan_rows, "沿用上一版的 SHA-256 重新生成，结果和上一版一致，没有重算")

print("== 3 填写待判断")
filled = {"DCIM\\DSC_0001.NEF": os.path.join(A, "01_Album", "Camera", "测试拍摄", "DSC_0001.NEF"),
          "个人成果\\证书.pdf": os.path.join(A, "05_Documents", "Certificates", "证书.pdf"),
          "photo\\2023\\.trashed-1681222065-IMG20230312135223.heic":
              os.path.join(lib, "Photos", "2023", ".trashed-1681222065-IMG20230312135223.heic")}
all_rows = list(csv.DictReader(open(plan, encoding="utf-8-sig")))
for r in all_rows:
    rel = os.path.relpath(r["原路径"], INBOX)
    if rel in filled:
        r["目标路径"], r["动作"] = filled[rel], "移动"
write_plan(plan, all_rows)

print("== 4 检查（不移动）")
run(os.path.join(SCRIPTS, "apply_moves.py"), plan, movelog, "--archive", A)
expect(snapshot(A) == before, "只检查时一个文件都没动")
expect(not os.path.exists(movelog), "只检查时不写移动记录")

print("== 5 执行")
run(os.path.join(SCRIPTS, "apply_moves.py"), plan, movelog, "--archive", A, "--run", "--prune-empty", INBOX)
after = snapshot(A)
expect(sorted(after.values()) == sorted(before.values()), "执行后文件内容一个不少、一个不多（按 SHA-256 比较）")
expect(os.path.isfile(os.path.join(lib, "Photos", "2019", "IMG_20190505_101010（DCIM）.jpg")), "同名不同内容的加了（DCIM）后缀")
expect(os.path.isfile(os.path.join(lib, "Photos", "2019", "IMG_20190505_101010.jpg")) and
       snapshot(os.path.join(lib, "Photos", "2019"))["IMG_20190505_101010.jpg"] == before["01_Album\\Library\\Photos\\2019\\IMG_20190505_101010.jpg"],
       "档案里原有的同名文件没被覆盖")
left = [os.path.relpath(os.path.join(d, x), INBOX) for d, ds, fs in os.walk(INBOX) for x in ds + fs]
expect(left == ["空目录保留"], f"待整理只剩原本就空着的文件夹（实际 {left}）")

print("== 6 核对")
r = run(os.path.join(SCRIPTS, "verify_moves.py"), movelog)
expect(r.returncode == 0, "核对全部通过")

print("== 7 增量更新索引")
r = run(os.path.join(SCRIPTS, "hash_index.py"), A, index, "--exclude", "01_Album\\待整理", "To Delete", "--seed", movelog)
expect("29 个文件，沿用旧值 29 个，新算 0 个" in r.stdout, "原有的 2 个和移进来的 27 个都沿用已知的 SHA-256，不重算")
fresh = {r["相对路径"]: r["SHA-256"] for r in csv.DictReader(open(index, encoding="utf-8-sig"))}
expect(all(fresh[k] == v for k, v in snapshot(A).items() if k in fresh) and len(fresh) == 29, "沿用的 SHA-256 和文件实际内容一致")

print("== 8 回退")
run(os.path.join(SCRIPTS, "undo_moves.py"), movelog)
run(os.path.join(SCRIPTS, "undo_moves.py"), movelog, "--run")
restored = snapshot(A)
expect(restored == before, "回退后每个文件都回到了原来的路径，内容不变")

print("== 9 待整理在档案外：目标已有同内容文件时，重复的仍进 To Delete")
OUT = os.path.join(HERE, "外部待整理")
raw(os.path.join(OUT, "sub", "desktop.ini"), b"[.ShellClassInfo]\r\n")
raw(os.path.join(A, "To Delete", "外部待整理", "sub", "desktop.ini"), b"[.ShellClassInfo]\r\n")  # 上一批已进 To Delete 的同内容文件
plan2, log2 = os.path.join(REC, "计划2.csv"), os.path.join(REC, "移动记录2.csv")
run(os.path.join(SCRIPTS, "plan_moves.py"), "--inbox", OUT, "--archive", A, "--index", index, "--out", plan2)
run(os.path.join(SCRIPTS, "apply_moves.py"), plan2, log2, "--archive", A, "--run")
if os.path.isfile(log2):
    with open(log2, encoding="utf-8-sig", newline="") as fh:
        landed = os.path.normpath(next(csv.DictReader(fh))["新路径"])
    expect(os.path.normcase(landed).startswith(os.path.normcase(os.path.join(A, "To Delete")) + "\\") and os.path.isfile(landed),
           f"待整理在档案外时，重复的文件仍进 To Delete（实际 {os.path.relpath(landed, HERE)}）")
else:
    expect(False, "待整理在档案外时，未生成移动记录")

shutil.rmtree(HERE, ignore_errors=True)
print("\n结果：", "全部通过" if not failures else f"{len(failures)} 项失败：{failures}")
sys.exit(1 if failures else 0)
