#!/usr/bin/env python3
"""从 bixiti-compulsory1-effective.json 构建 knowledge-graph/* 产物。"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "bixiti-compulsory1-effective.json"
OUT = Path(__file__).resolve().parent

NOISE_QTYPE = re.compile(
    r"^(刷|一、|二、|三、|考点|单项|多项|非选择|模块|新情境|新定义)|（续）|本题共"
)
CHAPTER_ORDER = [
    "第一章 描述运动的基本概念",
    "第二章 匀变速直线运动的规律",
    "第三章 相互作用",
    "第四章 牛顿运动定律",
    "题型专练",
]
CHAPTER_ID = {
    "第一章 描述运动的基本概念": "ch1",
    "第二章 匀变速直线运动的规律": "ch2",
    "第三章 相互作用": "ch3",
    "第四章 牛顿运动定律": "ch4",
    "题型专练": "chx",
}
LAYER_MAP = {
    "concept": ("概念", "concept"),
    "law_rep": ("规律", "law"),
    "method": ("方法", "method"),
    "model": ("模型", "model"),
    "context": ("情景", "context"),
}
MIN_LAYER = 2
MIN_MISC = 2


def slug(s: str, n: int = 12) -> str:
    return hashlib.sha1(s.encode()).hexdigest()[:n]


def is_topic_qtype(qt: str | None) -> bool:
    if not qt:
        return False
    if NOISE_QTYPE.search(qt):
        return False
    return len(qt) >= 2


def clean_title(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())


def main() -> int:
    if not SRC.exists():
        print(f"missing {SRC}", file=sys.stderr)
        return 1
    data = json.loads(SRC.read_text(encoding="utf-8"))
    meta_src = data["meta"]
    qs = data["questions"]

    nodes: list[dict] = []
    by_id: dict[str, dict] = {}

    def add_node(**kw):
        nid = kw["id"]
        if nid in by_id:
            return by_id[nid]
        nodes.append(kw)
        by_id[nid] = kw
        return kw

    add_node(
        id="book:bixiti-c1",
        title="高中必刷题·物理·必修一",
        kind="book",
        level=1,
        parent_id=None,
        chapter=None,
        source="book",
        description=meta_src.get("title"),
    )
    for ch in CHAPTER_ORDER:
        add_node(
            id=f"chapter:{CHAPTER_ID[ch]}",
            title=ch,
            kind="chapter",
            level=2,
            parent_id="book:bixiti-c1",
            chapter=ch,
            source="book_structure",
        )

    prim_by_ch: dict[str, Counter] = defaultdict(Counter)
    layer_by_ch: dict = defaultdict(lambda: defaultdict(Counter))
    misc_by_ch: dict[str, Counter] = defaultdict(Counter)
    topic_by_ch: dict[str, Counter] = defaultdict(Counter)
    lt_labels: dict[str, Counter] = defaultdict(Counter)
    lt_chapter: dict[str, Counter] = defaultdict(Counter)
    lt_qcount: Counter = Counter()

    for q in qs:
        ch = q.get("chapter") or "题型专练"
        qt = q.get("question_type")
        if is_topic_qtype(qt):
            topic_by_ch[ch][clean_title(qt)] += 1
        te = q.get("teaching_extra") or {}
        prof = te.get("llm_difficulty_profile") or {}
        labels_for_lt = []
        for p in prof.get("primary_knowledge") or []:
            p = clean_title(p)
            if p:
                prim_by_ch[ch][p] += 1
                labels_for_lt.append(p)
        for layer, arr in (prof.get("layers") or {}).items():
            for x in arr or []:
                x = clean_title(x)
                if x:
                    layer_by_ch[ch][layer][x] += 1
        for m in prof.get("misconceptions") or []:
            m = clean_title(m)
            if m:
                misc_by_ch[ch][m] += 1
        for link in q.get("knowledge_links") or []:
            tid = link["target_id"]
            lt_qcount[tid] += 1
            lt_chapter[tid][ch] += 1
            for lab in labels_for_lt:
                lt_labels[tid][lab] += 1

    for ch, cnt in prim_by_ch.items():
        cid = CHAPTER_ID.get(ch, "chx")
        for title, n in cnt.items():
            add_node(
                id=f"kp:{cid}:{slug(title)}",
                title=title,
                kind="知识点",
                level=3,
                parent_id=f"chapter:{cid}",
                chapter=ch,
                source="primary_knowledge",
                question_hint_count=n,
            )

    for ch, cnt in topic_by_ch.items():
        cid = CHAPTER_ID.get(ch, "chx")
        for title, n in cnt.items():
            add_node(
                id=f"topic:{cid}:{slug(title)}",
                title=title,
                kind="专题",
                level=3,
                parent_id=f"chapter:{cid}",
                chapter=ch,
                source="question_type",
                question_hint_count=n,
            )

    for ch, layers in layer_by_ch.items():
        cid = CHAPTER_ID.get(ch, "chx")
        for layer, cnt in layers.items():
            kind_cn, kind_en = LAYER_MAP.get(layer, (layer, layer))
            for title, n in cnt.items():
                if n < MIN_LAYER:
                    continue
                parent = f"kp:{cid}:{slug(title)}"
                if parent not in by_id:
                    parent = f"chapter:{cid}"
                nid = f"layer:{kind_en}:{cid}:{slug(title)}"
                if nid in by_id:
                    by_id[nid]["question_hint_count"] += n
                    continue
                add_node(
                    id=nid,
                    title=title,
                    kind=kind_cn,
                    level=4 if parent.startswith("kp:") else 3,
                    parent_id=parent if parent in by_id else f"chapter:{cid}",
                    chapter=ch,
                    source=f"layer:{layer}",
                    layer=kind_cn,
                    question_hint_count=n,
                )

    for ch, cnt in misc_by_ch.items():
        cid = CHAPTER_ID.get(ch, "chx")
        for title, n in cnt.items():
            if n < MIN_MISC:
                continue
            title_s = title[:77] + "…" if len(title) > 80 else title
            add_node(
                id=f"misc:{cid}:{slug(title_s)}",
                title=title_s,
                kind="易错点",
                level=4,
                parent_id=f"chapter:{cid}",
                chapter=ch,
                source="misconception",
                question_hint_count=n,
            )

    legacy_nodes = []
    for tid, n in lt_qcount.items():
        ch = lt_chapter[tid].most_common(1)[0][0]
        cid = CHAPTER_ID.get(ch, "chx")
        top = lt_labels[tid].most_common(1)
        label = top[0][0] if top else f"知识节点 {tid[-8:]}"
        conf = top[0][1] / n if top else 0
        mapped = f"kp:{cid}:{slug(label)}" if top else None
        legacy_nodes.append(
            {
                "id": tid,
                "title": label,
                "kind": "legacy_link_target",
                "chapter": ch,
                "question_count": n,
                "label_confidence": round(conf, 3),
                "maps_to": mapped if mapped in by_id else None,
                "top_labels": [
                    {"name": a, "count": b}
                    for a, b in lt_labels[tid].most_common(5)
                ],
            }
        )
    legacy_by_id = {x["id"]: x for x in legacy_nodes}

    edges = []
    for n in nodes:
        if n.get("parent_id"):
            edges.append(
                {
                    "id": f"e:{n['parent_id']}->{n['id']}",
                    "source": n["parent_id"],
                    "target": n["id"],
                    "rel": "contains",
                    "weight": 1,
                }
            )

    co: dict[str, Counter] = defaultdict(Counter)
    for q in qs:
        ch = q.get("chapter") or "题型专练"
        cid = CHAPTER_ID.get(ch, "chx")
        prof = (q.get("teaching_extra") or {}).get("llm_difficulty_profile") or {}
        prims = [clean_title(p) for p in (prof.get("primary_knowledge") or []) if p]
        ids = [f"kp:{cid}:{slug(p)}" for p in prims if f"kp:{cid}:{slug(p)}" in by_id]
        for i, a in enumerate(ids):
            for b in ids[i + 1 :]:
                x, y = sorted([a, b])
                co[x][y] += 1
    for a, bs in co.items():
        for b, w in bs.items():
            if w >= 3:
                edges.append(
                    {
                        "id": f"e:rel:{a}:{b}",
                        "source": a,
                        "target": b,
                        "rel": "co_assessed",
                        "weight": w,
                    }
                )

    q_links = []
    for q in qs:
        ch = q.get("chapter") or "题型专练"
        cid = CHAPTER_ID.get(ch, "chx")
        te = q.get("teaching_extra") or {}
        prof = te.get("llm_difficulty_profile") or {}
        seen = set()
        book_code = f"{q.get('page')}·{q.get('column')}·{q.get('question_no')}"

        def link(kid, role, weight, source, title=None):
            if kid not in by_id and not str(kid).startswith("lt-"):
                return
            key = (q["id"], kid, role)
            if key in seen:
                return
            seen.add(key)
            q_links.append(
                {
                    "question_id": q["id"],
                    "display_code": q.get("display_code"),
                    "book_code": book_code,
                    "knowledge_id": kid,
                    "knowledge_title": title
                    or (by_id.get(kid) or {}).get("title")
                    or (legacy_by_id.get(kid) or {}).get("title"),
                    "role": role,
                    "weight": round(float(weight), 3),
                    "source": source,
                    "chapter": ch,
                    "column": q.get("column"),
                    "page": q.get("page"),
                    "question_no": q.get("question_no"),
                }
            )

        for p in prof.get("primary_knowledge") or []:
            p = clean_title(p)
            link(
                f"kp:{cid}:{slug(p)}",
                "primary",
                1.0,
                "teaching_extra.primary_knowledge",
                p,
            )

        for layer, arr in (prof.get("layers") or {}).items():
            kind_cn, kind_en = LAYER_MAP.get(layer, (layer, layer))
            for x in arr or []:
                x = clean_title(x)
                kid = f"layer:{kind_en}:{cid}:{slug(x)}"
                if kid in by_id:
                    link(kid, kind_en, 0.7, f"teaching_extra.layers.{layer}", x)
                else:
                    kid2 = f"kp:{cid}:{slug(x)}"
                    if kid2 in by_id:
                        link(
                            kid2,
                            kind_en,
                            0.55,
                            f"teaching_extra.layers.{layer}->kp",
                            x,
                        )

        for m in prof.get("misconceptions") or []:
            m0 = clean_title(m)
            m = m0[:77] + "…" if len(m0) > 80 else m0
            kid = f"misc:{cid}:{slug(m)}"
            if kid in by_id:
                link(kid, "misconception", 0.5, "teaching_extra.misconceptions", m)

        qt = q.get("question_type")
        if is_topic_qtype(qt):
            t = clean_title(qt)
            link(f"topic:{cid}:{slug(t)}", "topic", 0.6, "question_type", t)

        link(f"chapter:{cid}", "chapter", 0.3, "chapter", ch)

        for lk in q.get("knowledge_links") or []:
            tid = lk["target_id"]
            w = lk.get("weight") or 0.5
            mapped = (legacy_by_id.get(tid) or {}).get("maps_to")
            if mapped:
                link(mapped, "legacy_mapped", w, "knowledge_links+label_resolve")
            link(tid, "legacy_raw", w, "knowledge_links.target_id")

    qc = Counter(
        l["knowledge_id"]
        for l in q_links
        if l["role"]
        in (
            "primary",
            "topic",
            "legacy_mapped",
            "concept",
            "law",
            "method",
            "model",
            "context",
            "misconception",
        )
    )
    for n in nodes:
        n["linked_questions"] = qc.get(n["id"], 0)

    rev: dict[str, list] = defaultdict(list)
    for l in q_links:
        if l["role"] != "primary":
            continue
        rev[l["knowledge_id"]].append(
            {
                "question_id": l["question_id"],
                "display_code": l["display_code"],
                "book_code": l["book_code"],
                "weight": l["weight"],
            }
        )
    for k, arr in list(rev.items()):
        seen = set()
        out_arr = []
        for x in arr:
            if x["question_id"] in seen:
                continue
            seen.add(x["question_id"])
            out_arr.append(x)
        rev[k] = out_arr

    stats = {
        "book": meta_src.get("book"),
        "book_id": meta_src.get("book_id"),
        "generated_from": "bixiti-compulsory1-effective.json",
        "question_count": len(qs),
        "knowledge_nodes": len(nodes),
        "by_kind": dict(Counter(n["kind"] for n in nodes)),
        "hierarchy_edges": sum(1 for e in edges if e["rel"] == "contains"),
        "related_edges": sum(1 for e in edges if e["rel"] != "contains"),
        "question_links": len(q_links),
        "links_by_role": dict(Counter(l["role"] for l in q_links)),
        "legacy_targets": len(legacy_nodes),
        "legacy_mapped": sum(1 for x in legacy_nodes if x.get("maps_to")),
        "filter": {"min_layer_count": MIN_LAYER, "min_misc_count": MIN_MISC},
        "chapters": {
            ch: {
                "questions": sum(1 for q in qs if q.get("chapter") == ch),
                "nodes": sum(1 for n in nodes if n.get("chapter") == ch),
                "primary_kp": sum(
                    1
                    for n in nodes
                    if n.get("chapter") == ch and n["kind"] == "知识点"
                ),
            }
            for ch in CHAPTER_ORDER
        },
        "top_primary_knowledge": [
            {"title": t, "count": c}
            for t, c in Counter(
                clean_title(p)
                for q in qs
                for p in (
                    (q.get("teaching_extra") or {})
                    .get("llm_difficulty_profile")
                    or {}
                ).get("primary_knowledge")
                or []
            ).most_common(30)
        ],
    }

    OUT.mkdir(exist_ok=True)
    (OUT / "meta.json").write_text(
        json.dumps(
            {
                "title": "必刷题必修一 · 知识图谱",
                "schema_version": 2,
                "description": "章 → 知识点/专题 → 六类微概念(≥2次) / 易错点(≥2次)。题目经 primary、layers、misconception、legacy 挂接。",
                "source_export": {
                    "file": "bixiti-compulsory1-effective.json",
                    "book_id": meta_src.get("book_id"),
                    "question_count": meta_src.get("question_count"),
                    "generated_at": meta_src.get("generated_at"),
                },
                "stats": stats,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "nodes.json").write_text(
        json.dumps(
            {
                "count": len(nodes),
                "nodes": sorted(
                    nodes, key=lambda n: (n["level"], n.get("chapter") or "", n["title"])
                ),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "edges.json").write_text(
        json.dumps({"count": len(edges), "edges": edges}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (OUT / "legacy-targets.json").write_text(
        json.dumps(
            {
                "count": len(legacy_nodes),
                "note": "knowledge_links.target_id 原库无 name；按共现 primary_knowledge 解析 maps_to",
                "targets": sorted(legacy_nodes, key=lambda x: -x["question_count"]),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "question-links.json").write_text(
        json.dumps(
            {
                "count": len(q_links),
                "roles": dict(Counter(l["role"] for l in q_links)),
                "links": q_links,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "knowledge-to-questions.json").write_text(
        json.dumps(
            {
                "note": "仅 primary：知识点 → 题目（book_code = 页·栏目·题号）",
                "count": len(rev),
                "map": rev,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    q_index = []
    for q in qs:
        ch = q.get("chapter") or ""
        cid = CHAPTER_ID.get(ch, "chx")
        prof = (q.get("teaching_extra") or {}).get("llm_difficulty_profile") or {}
        prims = [clean_title(p) for p in (prof.get("primary_knowledge") or []) if p]
        q_index.append(
            {
                "id": q["id"],
                "display_code": q.get("display_code"),
                "book_pos": {
                    "chapter": ch,
                    "page": q.get("page"),
                    "column": q.get("column"),
                    "question_no": q.get("question_no"),
                    "code": f"{q.get('page')}·{q.get('column')}·{q.get('question_no')}",
                },
                "question_type": q.get("question_type"),
                "primary_knowledge": prims,
                "primary_node_ids": [f"kp:{cid}:{slug(p)}" for p in prims],
                "legacy_target_ids": [
                    lk["target_id"] for lk in (q.get("knowledge_links") or [])
                ],
                "difficulty": q.get("difficulty"),
                "knowledge_label": (q.get("teaching_extra") or {}).get(
                    "knowledge_label"
                ),
            }
        )
    (OUT / "question-index.json").write_text(
        json.dumps(
            {"count": len(q_index), "questions": q_index}, ensure_ascii=False, indent=2
        ),
        encoding="utf-8",
    )
    (OUT / "stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "nodes": len(nodes),
                "edges": len(edges),
                "links": len(q_links),
                "by_kind": stats["by_kind"],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
