# archive-organizer

> **Safe, verifiable, and reversible batch file archival pipeline for Windows (NTFS / exFAT), packaged with an Agent Skill workflow.**  
> Deterministic Python scripts handle SHA-256 indexing, dry-run CSV planning, same-drive non-overwriting moves, post-move hash verification, and one-command rollback — AI only resolves ambiguous boundary decisions.  
> **Scope:** Windows same-drive archival only; files are never deleted or overwritten in place.

---

## 一、定位与核心设计

`archive-organizer` 是一个**安全优先的本地文件批处理归档流水线**，同时附带标准化 [SKILL.md](./SKILL.md) 供 Coding Agent 编排调用。

核心设计原则是**决策与执行分离**：
- **Agent / 人工层**只读取规则和摘要、为脚本无法自动判定的文件指定去向，**绝不直接调用 shell 删改文件**；
- **执行层**全部收敛到 5 个极简、零外部复杂依赖的确定性 Python 脚本中，完成「建索引 → 空跑出计划 → 人工确认 → 同盘改名 → SHA-256 核对 → 日志逆向回退」完整闭环。

## 二、安全流水线

```mermaid
flowchart LR
    A[1. hash_index.py<br/>SHA-256 增量索引] --> B[2. plan_moves.py<br/>只读扫描 + 查重 + 损坏检测]
    B --> C[生成 plan.csv<br/>人工 / Agent 填写待判断项]
    C --> D[3. apply_moves.py<br/>预检 pass 后 --run 同盘改名]
    D --> E[4. verify_moves.py<br/>逐条核对新位置与 SHA-256]
    D -. 异常或需撤销 .-> F[undo_moves.py<br/>按移动日志倒序回退]
```

### 明确承诺与安全边界（不做什么）

1. **绝不直接删除任何文件**：重复文件、损坏图片、系统垃圾（`Thumbs.db`、`.DS_Store`、`._*`、未完成下载等）一律隔离移入 `<archive_root>\To Delete\`，由人最终决定清理与否；`--prune-empty` 仅清理本批移空后的空目录。
2. **绝不覆盖目标文件**：同名且内容一致进 `To Delete`；同名但内容不同自动添加 `（来源文件夹名）` 后缀。
3. **不支持跨盘移动**：所有变更均通过同盘 `os.rename` 完成，预检发现源文件与目标不在同一盘符直接阻断执行。

### 如实说明的边界与不保证事项

- **仅支持 Windows（NTFS / exFAT）**：脚本的「同名不覆盖」安全语义依赖 Windows 下 `os.rename` 遇已有目标即抛错的特性；项目未做跨平台（Linux / macOS）覆盖保护与测试。
- **exFAT 本身无文件系统日志**：当档案放在外接 exFAT 移动硬盘时，仍需避免操作期间热拔插或主机休眠。
- **单步落盘时序窗口**：`apply_moves.py` 先执行 `os.rename`，再以 `flush() + os.fsync()` 写入移动记录；若恰好在两行之间发生进程崩溃或断电，极端情况下该单条记录会漏记（导致无法通过 `undo_moves.py` 自动移回这一条）。

---

## 三、快速开始（使用虚拟环境 + 端到端自测）

> **注意**：脚本使用 `python -I` 隔离模式运行，不会读取用户级（`--user`）`site-packages`。建议使用独立的 `.venv` 虚拟环境安装依赖。

```powershell
git clone https://github.com/Excalibursoran/archive-organizer.git
cd archive-organizer

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 在系统临时目录中自动构造合成样本跑完 9 步全流程自测（不会改动真实目录）
python -I -X utf8 tests\run_test.py
```

自测将在临时目录内验证：增量建索引、`plan_moves` 规则与冲突判定、沿用上一版哈希、`apply_moves` 空跑预检与正式移动、`verify_moves` 核对、带 `--seed` 索引更新、`undo_moves` 完整回退，以及外部待整理目录重名入 `To Delete` 边界，最终以退出码 `0` 结束。

### 计划表输出格式（示例，含虚构路径）

`plan_moves.py` 生成的 UTF-8 CSV 计划表在确认阶段可直接用表格或脚本编辑「目标路径」与「动作」列（以下为示例格式）：

```csv
原路径,目标路径,动作,依据,字节数,SHA-256
D:\Incoming\DCIM\IMG_20220501_101010.jpg,D:\Archive\01_Album\Library\Photos\2022\IMG_20220501_101010.jpg,移动,EXIF 2022,2048576,3a7bd3e2360a3d29...
D:\Incoming\DCIM\copy_of_old.jpg,D:\Archive\To Delete\Incoming\DCIM\copy_of_old.jpg,重复,与档案中 01_Album\Library\Photos\2021\old.jpg 内容相同,1843200,9f86d081884c7d65...
D:\Incoming\DCIM\broken.jpg,D:\Archive\To Delete\损坏文件\Incoming\DCIM\broken.jpg,损坏,图片打不开,4096,e3b0c44298fc1c14...
D:\Incoming\Docs\ProjectPlan.pdf,,待判断,需按规则判断：.pdf,512000,4b227777d4dd1fc6...
```

---

## 四、使用方式

### 方式 1：作为 Agent Skill 使用

将仓库目录放入支持 Agent Skill 的目录（如 `.agents/skills/archive-organizer`），向 Agent 提供三个位置：
1. 档案根目录（如 `D:\Archive`）
2. 索引与日志目录（如 `D:\ArchiveLogs`，**须位于档案目录外**）
3. 规则文件（参考 [examples/rules.example.md](./examples/rules.example.md)）

Agent 将严格按照 [SKILL.md](./SKILL.md) 完成计划生成、汇报确认、执行、核对与索引更新。

### 方式 2：脱离 Agent，手动 4 步运行 CLI

```powershell
# 1. 建立或增量更新档案 SHA-256 索引
python -I -X utf8 scripts\hash_index.py D:\Archive D:\ArchiveLogs\index.csv --exclude "待整理" "To Delete"

# 2. 生成 dry-run 移动计划（不改动任何文件），在 plan.csv 中手工补齐“待判断”行的目标路径与“移动”动作
python -I -X utf8 scripts\plan_moves.py --inbox D:\Incoming --archive D:\Archive --index D:\ArchiveLogs\index.csv --out D:\ArchiveLogs\plan.csv

# 3. 先空跑预检（不带 --run），确认 0 个问题后再加 --run 正式执行
python -I -X utf8 scripts\apply_moves.py D:\ArchiveLogs\plan.csv D:\ArchiveLogs\moves.csv --archive D:\Archive
python -I -X utf8 scripts\apply_moves.py D:\ArchiveLogs\plan.csv D:\ArchiveLogs\moves.csv --archive D:\Archive --run --prune-empty D:\Incoming

# 4. 逐条核对 SHA-256 并增量更新索引（若需撤销，可执行 undo_moves.py D:\ArchiveLogs\moves.csv --run）
python -I -X utf8 scripts\verify_moves.py D:\ArchiveLogs\moves.csv
python -I -X utf8 scripts\hash_index.py D:\Archive D:\ArchiveLogs\index.csv --exclude "待整理" "To Delete" --seed D:\ArchiveLogs\moves.csv
```

---

## 五、目录结构

- [SKILL.md](./SKILL.md) — Agent 编排规范与操作约束
- [scripts/hash_index.py](./scripts/hash_index.py) — 基于 `(文件名, 字节数, mtime_ns)` 与 `--seed` 的 SHA-256 增量索引
- [scripts/plan_moves.py](./scripts/plan_moves.py) — 只读扫描、图片头检测、规则匹配与计划 CSV 生成
- [scripts/apply_moves.py](./scripts/apply_moves.py) — 预检阻断、同盘重命名防覆盖、冲突后缀与移动日志写入
- [scripts/verify_moves.py](./scripts/verify_moves.py) — 移动后存在性、大小与 SHA-256 校验
- [scripts/undo_moves.py](./scripts/undo_moves.py) — 基于日志的逆向回退
- [tests/run_test.py](./tests/run_test.py) — 9 步端到端临时目录集成测试
- [examples/rules.example.md](./examples/rules.example.md) — 通用归档规则模板

## License

[MIT](./LICENSE)
