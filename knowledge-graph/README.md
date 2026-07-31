# 必刷题必修一 · 知识图谱与题目关系

数据来源：同分支根目录

- `bixiti-compulsory1-effective.json`（完整题 + teaching_extra + knowledge_links）
- `bixiti-compulsory1-effective-index.json`（索引摘要）

由 `build_knowledge_graph.py` 从导出重建本目录产物。

## 图谱结构（最多四级）

```text
book:bixiti-c1          高中必刷题·物理·必修一
 └─ chapter:ch1..ch4/chx  章
     ├─ kp:*              知识点（primary_knowledge，跨题汇总）
     ├─ topic:*           专题（清洗后的 question_type）
     ├─ layer:*           六类微概念（concept/law/method/model/context，出现≥2）
     └─ misc:*            易错点（出现≥2）
```

另有网状边 `co_assessed`：同一题 primary 知识点共现 ≥3 次。

## 题目 ↔ 知识点

| 角色 `role` | 含义 | 权重来源 |
|---|---|---|
| `primary` | 主考知识点 | teaching_extra.llm_difficulty_profile.primary_knowledge |
| `concept/law/method/model/context` | 六类层次 | layers.*（命中图谱节点时） |
| `misconception` | 易错点 | misconceptions（命中图谱节点时） |
| `topic` | 书中专题栏 | question_type（过滤“刷提升”等栏目噪声） |
| `chapter` | 所属章 | chapter 字段 |
| `legacy_mapped` | 原库 lt-* 解析后 | knowledge_links + 共现标签 |
| `legacy_raw` | 原库 target_id | knowledge_links.target_id |

书号 `book_code` = `{page}·{column}·{question_no}`，例如 `1·刷基础·1`。

## 文件说明

| 文件 | 说明 |
|---|---|
| `meta.json` | 标题、schema、统计摘要 |
| `stats.json` | 节点/边/链接统计 |
| `nodes.json` | 知识节点（层级树） |
| `edges.json` | contains + co_assessed |
| `question-links.json` | 题→点 全量边（含 role/weight） |
| `question-index.json` | 每题 primary 与书位速查 |
| `knowledge-to-questions.json` | 知识点→题目（仅 primary） |
| `legacy-targets.json` | 原 lt-* 解析与 maps_to |

## 规模（schema v2）

以生成时 `stats.json` 为准，约：

- 549 题
- ~1000 知识节点（章 + 知识点 + 专题 + 六类 + 易错）
- ~7700 题-点链接
- 434 个 legacy lt-* 目标（约 99% 可 maps_to 到知识点）

## 重建

```bash
python3 knowledge-graph/build_knowledge_graph.py
# 需在仓库根目录，依赖 bixiti-compulsory1-effective.json
```

## 使用建议

1. **导航/检索**：`nodes.json` 树 + `question-index.json`
2. **按点找题**：`knowledge-to-questions.json`
3. **诊断六类**：滤 `question-links.json` 的 role ∈ concept/law/method/model/context
4. **对接旧系统**：`legacy-targets.json` 的 `maps_to` 对齐原 `lt-*` id
