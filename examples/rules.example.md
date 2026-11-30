# 档案整理规则示例（模板）

本文件为脱敏后的通用规则模板，供参考和按需修改。实际使用时，请将其放在档案目录外或自定义路径下。

## 一、基本原则

1. 所有待清理文件（重复、损坏图片、系统残留文件）只移入 `To Delete\` 对应子目录，**不直接删除**。
2. 索引与移动记录必须放在档案根目录之外（例如 `D:\ArchiveLogs\`）。

## 二、现有结构

```text
<archive_root>\
├─ 01_Album\
│  ├─ Library\
│  │  ├─ Photos\<Year | Before 2015 | Undated | RAW>\
│  │  ├─ WeChat\<Year | Undated>\
│  │  ├─ Screenshots\
│  │  ├─ Videos\
│  │  └─ Live Photos\
│  ├─ Camera\<EventName>\
│  └─ Events\<YYYYMMDD EventName>\
├─ 02_Clubs & Projects\
│  └─ Projects\<ProjectName>\
├─ 05_Documents\
│  ├─ Projects\<ProjectName>\
│  ├─ School\<CourseOrLab>\
│  └─ Personal\
├─ 06_Reference\
│  └─ To Review\
└─ To Delete\
   └─ 损坏文件\
```

## 三、照片与媒体归档补充规则

- 相机拍摄（含 RAW、XMP 及附属文件）按单次活动整组归入 `01_Album\Camera\<事件名>\`。
- 明确属于某次专题活动的照片，使用 `--folder-rule` 整组归入 `01_Album\Events\<YYYYMMDD 活动名>\`。

## 四、文档与工程文件判断标准

- 代码工程、带外部链接的设计稿等互依赖目录，使用 `--keep-group` 整组保留（跳过组内查重）。
- 同一个项目下若同时有文档（Word/PDF/PPT/表格）和演示媒体，用 `--doc-rule` 将文档分流至 `05_Documents\Projects\<项目名>`，用 `--folder-rule` 将媒体分流至 `02_Clubs & Projects\Projects\<项目名>`。
- 无法确定归属的文件统一标为待确认，放入 `06_Reference\To Review\`。
