# archive-organizer

> [English README](README.en.md) · **Windows（NTFS / exFAT）可核对、可回退的批量文件归档流水线与 Agent Skill**

`archive-organizer` 将“意图判断”与“文件执行”分离：Coding Agent 或人工仅负责读规则与填写边界项，所有磁盘变更由 5 个确定性 Python 脚本按 **索引 → 空跑计划 → 确认 → 同盘改名 → SHA-256 核对 → 回退** 执行。

---

## 一、安全流水线

```mermaid
flowchart LR
    A["1. hash_index.py\nSHA-256 增量索引"] --> B["2. plan_moves.py\n只读扫描 + 查重 + 损坏检测"]
    B --> C["生成 plan.csv\n人工 / Agent 填写待判断项"]
    C --> D["3. apply_moves.py\n预检通过后 --run 同盘改名"]
    D --> E["4. verify_moves.py\n逐条核对新位置与 SHA-256"]
    D -. "需撤销时" .-> F["undo_moves.py\n按移动日志倒序回退"]
```

### 安全约束与适用前提

- **只隔离不删除**：重复文件、损坏图片与系统残留（`Thumbs.db`、`.DS_Store`、`._*`、`.lnk`、未完成下载等）统一移入 `<archive_root>\To Delete\`；`--prune-empty` 仅移除本次被移空的目录。
- **不覆盖、不跨盘**：所有变更通过 Windows 同盘 `os.rename` 完成（遇已有目标即抛错），预检阻断跨盘或超长路径（> 259 字符）；目标同名同内容进 `To Delete`，同名不同内容自动加 `（来源文件夹）` 后缀。
- **平台前提**：依赖 Windows 盘符检查与 `os.rename` 非覆盖语义，适用于 **Windows NTFS / exFAT** 同盘归档；exFAT 无文件系统日志，批量移动期间保持外接盘连接稳定且主机不休眠。
- **单步落盘时序**：`apply_moves.py` 先执行 `os.rename`，再通过 `flush() + os.fsync()` 写入移动记录；若两步之间发生断电或进程中断，该单条移动不会进入回退日志。

---

## 二、快速开始

脚本以 `python -I` 隔离模式运行，不读取用户级（`--user`）`site-packages`，请使用 `.venv` 虚拟环境安装依赖并运行 9 步临时目录自测（不会改动真实目录）：

```powershell
git clone https://github.com/Excalibursoran/archive-organizer.git
cd archive-organizer

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -I -X utf8 tests\run_test.py
```

自测覆盖：增量建索引、`plan_moves` 规则与冲突判定、沿用上一版哈希、`apply_moves` 空跑预检与执行、`verify_moves` 核对、`--seed` 更新索引、`undo_moves` 完整回退，以及外部待整理目录重复入 `To Delete` 边界（退出码 `0` 表示全部通过）。

### 计划表输出示例（虚构路径）

`plan_moves.py` 输出 UTF-8（BOM）CSV，确认阶段可直接修改「目标路径」与「动作」列：

```csv
原路径,目标路径,动作,依据,字节数,SHA-256
D:\Incoming\DCIM\IMG_20220501_101010.jpg,D:\Archive\01_Album\Library\Photos\2022\IMG_20220501_101010.jpg,移动,EXIF 2022,2048576,3a7bd3e2360a3d29...
D:\Incoming\DCIM\copy_of_old.jpg,D:\Archive\To Delete\Incoming\DCIM\copy_of_old.jpg,重复,与档案中 01_Album\Library\Photos\2021\old.jpg 内容相同,1843200,9f86d081884c7d65...
D:\Incoming\DCIM\broken.jpg,D:\Archive\To Delete\损坏文件\Incoming\DCIM\broken.jpg,损坏,图片打不开,4096,e3b0c44298fc1c14...
D:\Incoming\Docs\ProjectPlan.pdf,,待判断,需按规则判断：.pdf,512000,4b227777d4dd1fc6...
```

---

## 三、使用方式

### 方式 1：作为 Agent Skill 使用

将仓库放入 Agent Skill 目录（如 `.agents/skills/archive-organizer`），向 Agent 提供三个路径：
1. 档案根目录（如 `D:\Archive`）
2. 索引与日志目录（如 `D:\ArchiveLogs`，须位于档案目录之外）
3. 规则文件（模板见 [examples/rules.example.md](./examples/rules.example.md)）

Agent 将按 [SKILL.md](./SKILL.md) 完成计划生成、汇报确认、移动、核对与索引更新。

### 方式 2：手动 4 步运行 CLI

```powershell
# 1. 建立或增量更新 SHA-256 索引
python -I -X utf8 scripts\hash_index.py D:\Archive D:\ArchiveLogs\index.csv --exclude "待整理" "To Delete"

# 2. 生成 dry-run 计划；在 plan.csv 中补齐“待判断”行的目标路径与“移动”动作
python -I -X utf8 scripts\plan_moves.py --inbox D:\Incoming --archive D:\Archive --index D:\ArchiveLogs\index.csv --out D:\ArchiveLogs\plan.csv

# 3. 先检查（无 --run），确认 0 个问题后再正式执行
python -I -X utf8 scripts\apply_moves.py D:\ArchiveLogs\plan.csv D:\ArchiveLogs\moves.csv --archive D:\Archive
python -I -X utf8 scripts\apply_moves.py D:\ArchiveLogs\plan.csv D:\ArchiveLogs\moves.csv --archive D:\Archive --run --prune-empty D:\Incoming

# 4. 逐条核对 SHA-256 并增量更新索引（需回退时运行 undo_moves.py D:\ArchiveLogs\moves.csv --run）
python -I -X utf8 scripts\verify_moves.py D:\ArchiveLogs\moves.csv
python -I -X utf8 scripts\hash_index.py D:\Archive D:\ArchiveLogs\index.csv --exclude "待整理" "To Delete" --seed D:\ArchiveLogs\moves.csv
```

---

## 四、仓库结构

- [SKILL.md](./SKILL.md) — Agent 编排规范与操作约束
- [scripts/hash_index.py](./scripts/hash_index.py) — 基于 `(文件名, 字节数, mtime_ns)` 与 `--seed` 的 SHA-256 增量索引
- [scripts/plan_moves.py](./scripts/plan_moves.py) — 只读扫描、图片头检测、规则匹配与计划 CSV 生成
- [scripts/apply_moves.py](./scripts/apply_moves.py) — 预检阻断、同盘重命名、冲突后缀与移动日志写入
- [scripts/verify_moves.py](./scripts/verify_moves.py) — 移动后存在性、大小与 SHA-256 校验
- [scripts/undo_moves.py](./scripts/undo_moves.py) — 按日志倒序回退
- [tests/run_test.py](./tests/run_test.py) — 9 步临时目录端到端集成测试
- [examples/rules.example.md](./examples/rules.example.md) — 通用归档规则模板

## License

[MIT](./LICENSE)
