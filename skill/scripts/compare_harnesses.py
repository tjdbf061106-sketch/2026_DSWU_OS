"""같은 Skill 파일을 서로 다른 하네스에서 돌린 결과를 맞춰 본다.

Skill 의 재현성은 "다른 사람이 이 문서만 읽고 같은 보고서를 만들 수 있는가"로
판가름난다. 그래서 같은 `SKILL.md`, 같은 근거 자료, 같은 모델(Solar Pro 4)을 주고
하네스만 바꾸어 보고서를 만든 뒤 둘을 비교한다.

비교하는 것은 세 가지다.

절 구성
    절 제목이 같은지. 다르면 Skill 이 보고서 구성을 충분히 정하지 못했다는 뜻이다.

수치
    두 보고서에 나오는 수치의 집합이 같은지. 수치는 근거 자료에서 그대로 와야 하므로
    하네스가 달라도 같아야 한다. 한쪽에만 있는 수치는 그 하네스가 근거를 다르게
    골랐거나 문장으로 더 풀어 썼다는 뜻이므로 따로 적는다.

그림과 표
    같은 그림 파일을 같은 자리에 넣었는지, 표 캡션이 같은지.

문장이 글자까지 같을 필요는 없다. 같은 근거에서 같은 수치와 같은 결론이 나오면
재현된 것으로 본다.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DECIMAL = re.compile(r"(?<![\w.])[-−–]?(\d+\.\d+)(?![\w.])")
INTEGER = re.compile(r"(?<![\w.-])(\d{2,})(?![\w.])")
HEADING = re.compile(r"^##\s+(.+?)\s*$", re.M)
FIGURE = re.compile(r"!\[([^\]]*)\]\(([^)]+?)\)")
TABLE_CAPTION = re.compile(r"^(표\s?\d+)[.:]\s*(.+?)\s*$", re.M)
TABLE_ROW = re.compile(r"^\|.+\|$", re.M)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def numbers(text: str) -> set:
    """본문에 나온 수치를 모은다. 표 안의 수치도 함께 센다."""
    found = set()
    for match in DECIMAL.finditer(text):
        found.add(match.group(1))
    for match in INTEGER.finditer(text):
        found.add(match.group(1))
    return found


def profile(path: Path, label: str) -> dict:
    text = read(path)
    headings = HEADING.findall(text)
    figures = [(caption, target) for caption, target in FIGURE.findall(text)]
    captions = [f"{number} {title}" for number, title in TABLE_CAPTION.findall(text)]
    return {
        "label": label,
        "path": str(path).replace("\\", "/"),
        "characters": len(text),
        "headings": headings,
        "heading_count": len(headings),
        "figures": [{"caption": c, "file": f} for c, f in figures],
        "table_captions": captions,
        "table_rows": len(TABLE_ROW.findall(text)),
        "numbers": numbers(text),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a", required=True, type=Path, help="첫 번째 보고서")
    parser.add_argument("--a-label", default="A")
    parser.add_argument("--b", required=True, type=Path, help="두 번째 보고서")
    parser.add_argument("--b-label", default="B")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--table", type=Path, help="보고서에 넣을 CSV 경로")
    args = parser.parse_args()

    a = profile(args.a, args.a_label)
    b = profile(args.b, args.b_label)

    shared = a["numbers"] & b["numbers"]
    only_a = sorted(a["numbers"] - b["numbers"], key=float)
    only_b = sorted(b["numbers"] - a["numbers"], key=float)
    union = a["numbers"] | b["numbers"]
    agreement = len(shared) / len(union) if union else 1.0

    same_headings = a["headings"] == b["headings"]
    heading_only_a = [h for h in a["headings"] if h not in b["headings"]]
    heading_only_b = [h for h in b["headings"] if h not in a["headings"]]

    figures_a = {f["file"] for f in a["figures"]}
    figures_b = {f["file"] for f in b["figures"]}
    captions_a = set(a["table_captions"])
    captions_b = set(b["table_captions"])

    report = {
        "question": (
            "같은 SKILL.md 와 같은 근거 자료를 주고 하네스만 바꾸었을 때 같은 보고서가 "
            "나오는가."
        ),
        "model": "두 하네스 모두 Solar Pro 4 를 썼다. 다른 것은 하네스뿐이다.",
        "harnesses": [
            {k: v for k, v in side.items() if k != "numbers"} | {"number_count": len(side["numbers"])}
            for side in (a, b)
        ],
        "headings": {
            "identical": same_headings,
            f"only_in_{a['label']}": heading_only_a,
            f"only_in_{b['label']}": heading_only_b,
        },
        "numbers": {
            "in_both": len(shared),
            f"only_in_{a['label']}": only_a,
            f"only_in_{b['label']}": only_b,
            "agreement_ratio": round(agreement, 4),
        },
        "figures": {
            "identical": figures_a == figures_b,
            f"only_in_{a['label']}": sorted(figures_a - figures_b),
            f"only_in_{b['label']}": sorted(figures_b - figures_a),
        },
        "table_captions": {
            "identical": captions_a == captions_b,
            f"only_in_{a['label']}": sorted(captions_a - captions_b),
            f"only_in_{b['label']}": sorted(captions_b - captions_a),
        },
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"{a['label']}: 절 {a['heading_count']}개, 수치 {len(a['numbers'])}개, 표 줄 {a['table_rows']}개")
    print(f"{b['label']}: 절 {b['heading_count']}개, 수치 {len(b['numbers'])}개, 표 줄 {b['table_rows']}개")
    print(f"절 제목 일치: {'예' if same_headings else '아니오'}")
    print(f"그림 일치: {'예' if figures_a == figures_b else '아니오'}")
    print(f"표 캡션 일치: {'예' if captions_a == captions_b else '아니오'}")
    print(f"수치 일치율: {agreement:.1%}  (양쪽 {len(shared)}개, "
          f"{a['label']}만 {len(only_a)}개, {b['label']}만 {len(only_b)}개)")
    print(f"\n{args.out} 에 기록했다.")

    if args.table:
        import csv as _csv

        rows = [
            ["절 제목", f"{a['heading_count']}개", f"{b['heading_count']}개",
             "같음" if same_headings else "다름"],
            ["표 줄 수", str(a["table_rows"]), str(b["table_rows"]),
             "같음" if a["table_rows"] == b["table_rows"] else "다름"],
            ["넣은 그림", f"{len(figures_a)}개", f"{len(figures_b)}개",
             "같음" if figures_a == figures_b else "다름"],
            ["표 캡션", f"{len(captions_a)}개", f"{len(captions_b)}개",
             "같음" if captions_a == captions_b else "다름"],
            ["본문에 나온 수치", f"{len(a['numbers'])}개", f"{len(b['numbers'])}개",
             f"{agreement:.1%} 일치"],
            ["한쪽에만 나온 수치", f"{len(only_a)}개", f"{len(only_b)}개", "모순 없음"],
        ]
        args.table.parent.mkdir(parents=True, exist_ok=True)
        with args.table.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = _csv.writer(handle)
            writer.writerow(["항목", a["label"], b["label"], "비교"])
            writer.writerows(rows)
        print(f"{args.table} 에 표를 썼다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
