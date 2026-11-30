# archive-organizer

> [中文说明 (Chinese README)](README.md) · **Safe, SHA-256 verified, and reversible batch file archival pipeline + Agent Skill for Windows (NTFS / exFAT).**

`archive-organizer` separates decision making from filesystem mutation: a coding agent or human operator resolves ambiguous items in a dry-run CSV plan, while five deterministic Python scripts handle SHA-256 indexing, non-overwriting same-drive renames, post-move hash verification, and reverse rollback.

---

## 1. Safety Pipeline

```mermaid
flowchart LR
    A["1. hash_index.py\nIncremental SHA-256 index"] --> B["2. plan_moves.py\nRead-only scan, dedup, image verify"]
    B --> C["plan.csv (dry-run)\nHuman / Agent resolves pending rows"]
    C --> D["3. apply_moves.py\nPre-check pass then --run rename"]
    D --> E["4. verify_moves.py\nVerify path, size, SHA-256"]
    D -. "Rollback when needed" .-> F["undo_moves.py\nReverse move from log"]
```

### Operational Constraints & Scope

- **Quarantine only, no deletion:** Duplicates, corrupted images, and OS/temporary artifacts (`Thumbs.db`, `.DS_Store`, `._*`, `.lnk`, incomplete downloads) move under `<archive_root>\To Delete\`. `--prune-empty` removes only directories emptied by the current batch.
- **Same-drive non-overwriting moves:** `apply_moves.py` verifies matching drive letters, archive containment, and `<= 259` char paths before calling Windows `os.rename` (which raises on existing targets). Exact-hash collisions route to `To Delete`; differing content receives a `(<source_folder>)` suffix.
- **Platform prerequisites:** Designed for **Windows (NTFS / exFAT)** same-drive moves; the no-overwrite guarantee relies on Windows `os.rename` semantics. External exFAT drives lack filesystem journaling, so keep connections stable and prevent host sleep during batches.
- **Crash-consistency boundary:** `apply_moves.py` executes `os.rename` before `flush() + os.fsync()` writes the log row; power loss or process termination between those two calls leaves that single move unrecorded for `undo_moves.py`.

---

## 2. Quick Start

Scripts run with `python -I` (isolated mode, skipping `--user` `site-packages`). Use a virtual environment to run the 9-step temporary-directory integration suite:

```powershell
git clone https://github.com/Excalibursoran/archive-organizer.git
cd archive-organizer

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -I -X utf8 tests\run_test.py
```

The test suite verifies incremental indexing, rule precedence and conflict routing, `--reuse-plan` hash reuse, dry-run pre-checks, same-drive moves, SHA-256 verification, `--seed` index updates, full rollback, and external-inbox duplicate containment inside `To Delete` (exits `0` on full pass).

### Sample CSV Plan (Synthetic Paths)

> Note: CLI CSV headers and built-in status tokens use UTF-8-SIG Chinese labels (`原路径` source, `目标路径` target, `动作` action: `移动` move / `重复` duplicate / `损坏` broken / `系统文件` system / `待判断` pending).

```csv
原路径,目标路径,动作,依据,字节数,SHA-256
D:\Incoming\DCIM\IMG_20220501_101010.jpg,D:\Archive\01_Album\Library\Photos\2022\IMG_20220501_101010.jpg,移动,EXIF 2022,2048576,3a7bd3e2360a3d29...
D:\Incoming\DCIM\copy_of_old.jpg,D:\Archive\To Delete\Incoming\DCIM\copy_of_old.jpg,重复,与档案中 01_Album\Library\Photos\2021\old.jpg 内容相同,1843200,9f86d081884c7d65...
D:\Incoming\DCIM\broken.jpg,D:\Archive\To Delete\损坏文件\Incoming\DCIM\broken.jpg,损坏,图片打不开,4096,e3b0c44298fc1c14...
D:\Incoming\Docs\ProjectPlan.pdf,,待判断,需按规则判断：.pdf,512000,4b227777d4dd1fc6...
```

---

## 3. Usage

### Option 1: As an Agent Skill

Place this repository in your Agent Skill directory (e.g., `.agents/skills/archive-organizer`) and provide three paths:
1. Archive root (e.g., `D:\Archive`)
2. External index & log directory (e.g., `D:\ArchiveLogs`, outside the archive root)
3. Rule specification (see [examples/rules.example.md](./examples/rules.example.md))

The agent follows [SKILL.md](./SKILL.md) to plan, confirm with the user, execute, verify, and update the index.

### Option 2: Manual 4-Step CLI

```powershell
# 1. Build or incrementally update the archive SHA-256 index
python -I -X utf8 scripts\hash_index.py D:\Archive D:\ArchiveLogs\index.csv --exclude "待整理" "To Delete"

# 2. Generate dry-run plan; fill target paths and set action to "移动" for pending rows in plan.csv
python -I -X utf8 scripts\plan_moves.py --inbox D:\Incoming --archive D:\Archive --index D:\ArchiveLogs\index.csv --out D:\ArchiveLogs\plan.csv

# 3. Run pre-check first, then apply with --run
python -I -X utf8 scripts\apply_moves.py D:\ArchiveLogs\plan.csv D:\ArchiveLogs\moves.csv --archive D:\Archive
python -I -X utf8 scripts\apply_moves.py D:\ArchiveLogs\plan.csv D:\ArchiveLogs\moves.csv --archive D:\Archive --run --prune-empty D:\Incoming

# 4. Verify moves and seed index update (rollback via undo_moves.py D:\ArchiveLogs\moves.csv --run)
python -I -X utf8 scripts\verify_moves.py D:\ArchiveLogs\moves.csv
python -I -X utf8 scripts\hash_index.py D:\Archive D:\ArchiveLogs\index.csv --exclude "待整理" "To Delete" --seed D:\ArchiveLogs\moves.csv
```

---

## 4. Repository Structure

- [SKILL.md](./SKILL.md) — Agent workflow specification and operational constraints
- [scripts/hash_index.py](./scripts/hash_index.py) — Incremental SHA-256 indexer (`(basename, size, mtime_ns)` + `--seed`)
- [scripts/plan_moves.py](./scripts/plan_moves.py) — Read-only scanner, image header integrity check, and rule matcher
- [scripts/apply_moves.py](./scripts/apply_moves.py) — Pre-flight validator, same-drive atomic rename, collision suffixing, and move logger
- [scripts/verify_moves.py](./scripts/verify_moves.py) — Post-move path, byte-size, and SHA-256 verifier
- [scripts/undo_moves.py](./scripts/undo_moves.py) — Reverse rollback from move log
- [tests/run_test.py](./tests/run_test.py) — 9-step temporary-directory integration test suite
- [examples/rules.example.md](./examples/rules.example.md) — Generic rule template

## License

[MIT](./LICENSE)
