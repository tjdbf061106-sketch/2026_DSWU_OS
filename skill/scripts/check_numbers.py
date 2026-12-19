#!/usr/bin/env python
"""보고서의 수치가 모델 원자료에 있는 값인지 확인한다(근거 없는 수치 검출). 표준 라이브러리만 쓴다.

근거는 보고서가 아닌 자료에서만 찾는다. 예전 판은 `--dir` 아래를 전부 읽었는데 그 안에
`report/report.md` 가 있어서 보고서가 자기 자신과 일치하는 것만으로 통과할 수 있었다.
그러면 "모든 수치에 근거가 있다"는 말이 순환 논증이 된다. 그래서 보고서가 생성되는 폴더와
다른 하네스가 만든 보고서 사본은 근거에서 뺀다.

- 소수(예: 0.8881)는 소수 자릿수에 맞춰 반올림한 값이 원자료의 어느 수치와 같아야 한다.
- 두 자리 이상 정수(예: 142)는 원자료에 같은 정수가 있어야 한다. 연도와 URL 안의 숫자는 건너뛴다.
- 참고문헌 절은 건너뛴다. 그 절의 숫자는 DOI·권·쪽·연도이지 화학 결과가 아니고, 목록은
  모델이 쓰는 것이 아니라 `bibliography.json` 에서 그대로 삽입된다.
- 찾지 못한 수치는 줄 번호와 함께 출력하고 종료 코드 1 로 끝낸다. 이때는 보고서가 아니라
  원자료에서 값을 다시 가져온다.

사용: python check_numbers.py --report results/<이름>/report/report.md --dir results/<이름>
"""
import argparse
import json
import re
import sys
from pathlib import Path

DECIMAL = re.compile(r"(?<![\w.])[-−–]?(\d+\.\d+)(?![\w.])")
INTEGER = re.compile(r"(?<![\w.-])(\d{2,})(?![\w.])")
VERSION = re.compile(r"\d+\.\d+\.\d+")
URL = re.compile(r"https?://\S+")
DOI = re.compile(r"\b10\.\d{4,9}/\S+")
# 보고서가 만들어지는 자리와 다른 하네스의 보고서 사본. 근거로 쓰면 순환 논증이 된다.
EXCLUDE_PREFIXES = ("report/", "harness/")
# 보고서에서 읽어 만든 파일. 모델이 내놓은 값이 아니라 보고서의 값을 되비추므로
# 근거가 될 수 없다. --log 를 주지 않고 돌려도 빠지도록 경로로 못박는다.
DERIVED_FROM_REPORTS = (
    "raw/number_check.json",        # 이 검사가 남기는 기록
    "raw/harness_comparison.json",  # 두 보고서에서 뽑은 수치 목록을 담는다
)
EVIDENCE_SUFFIXES = {".json", ".csv", ".md", ".txt"}
BIBLIOGRAPHY_HEADING = re.compile(r"^##\s*\d+\.\s*참고문헌")


def clean(line):
    line = URL.sub(" ", line)
    line = DOI.sub(" ", line)
    line = VERSION.sub(" ", line)
    return re.sub(r"\([^)\s]*\.(?:png|jpe?g|svg|gif)\)(\{width=[\d.]+\})?", " ", line)


def evidence_files(root: Path, report: Path, log: Path | None = None):
    """근거로 쓸 파일과 뺀 파일을 함께 돌려준다.

    보고서 자신, 보고서가 만들어지는 폴더, 다른 하네스의 보고서 사본, 그리고 이 검사가
    남기는 기록을 뺀다. 검사 기록은 보고서에서 읽은 수치를 담으므로 그대로 두면 다음
    실행에서 보고서가 자기 자신을 근거로 삼게 된다.
    """
    used, skipped = [], []
    forbidden = {report.resolve()}
    if log is not None:
        forbidden.add(log.resolve())
    for rel_derived in DERIVED_FROM_REPORTS:
        forbidden.add((root / rel_derived).resolve())
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in EVIDENCE_SUFFIXES:
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith(EXCLUDE_PREFIXES) or path.resolve() in forbidden:
            skipped.append(rel)
        else:
            used.append(path)
    return used, skipped


def source_numbers(paths):
    decimals, integers = [], set()
    for path in paths:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        decimals += [float(x) for x in re.findall(r"\d+\.\d+", text)]
        integers |= set(re.findall(r"(?<![\w.])\d+(?![\w.])", text))
    return decimals, integers


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", required=True, type=Path)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--no-integers", action="store_true", help="정수는 확인하지 않는다")
    ap.add_argument("--log", type=Path, default=None,
                    help="검사 기록을 남길 경로. 기본값은 <dir>/raw/number_check.json 이다.")
    args = ap.parse_args()

    # 기본으로 기록을 남긴다. 기록이 근거에 섞이는 일이 없도록 경로를 미리 정해 둔다.
    if args.log is None:
        args.log = args.dir / "raw" / "number_check.json"
    used, skipped = evidence_files(args.dir, args.report, args.log)
    decimals, integers = source_numbers(used)

    rounded = {}
    bad, checked, skipped_lines = [], 0, 0
    in_bibliography = False
    for no, raw in enumerate(args.report.read_text(encoding="utf-8").splitlines(), 1):
        if raw.startswith("## "):
            in_bibliography = bool(BIBLIOGRAPHY_HEADING.match(raw))
        if in_bibliography:
            skipped_lines += 1
            continue
        line = clean(raw)
        for m in DECIMAL.finditer(line):
            token = m.group(1)
            places = len(token.split(".")[1])
            table = rounded.setdefault(places, {round(v, places) for v in decimals})
            checked += 1
            if round(float(token), places) not in table:
                bad.append((no, token, raw.strip()))
        if not args.no_integers:
            for m in INTEGER.finditer(DECIMAL.sub(" ", line)):
                token = m.group(1)
                if re.fullmatch(r"(19|20)\d\d", token):
                    continue
                checked += 1
                if token not in integers:
                    bad.append((no, token, raw.strip()))

    print("근거 파일 %d개를 읽었다. 보고서·하네스 사본 %d개는 근거에서 뺐다."
          % (len(used), len(skipped)))
    print("참고문헌 절 %d줄은 건너뛰었다(DOI·권·쪽 번호는 화학 결과가 아니다)." % skipped_lines)
    print("확인한 수치 %d개, 근거를 찾지 못한 수치 %d개" % (checked, len(bad)))
    for no, token, text in bad:
        print("  %d줄  %s  ← %s" % (no, token, text[:90]))

    if args.log:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        args.log.write_text(json.dumps({
            "report": args.report.as_posix(),
            "evidence_root": args.dir.as_posix(),
            "evidence_files": [p.relative_to(args.dir).as_posix() for p in used],
            "excluded_from_evidence": skipped,
            "exclude_rule": "보고서 자신, report/ · harness/ 아래 파일, 이 검사 기록은 근거로 쓰지 않는다",
            "bibliography_lines_skipped": skipped_lines,
            "checked": checked,
            "unverified": [{"line": n, "token": t} for n, t, _ in bad],
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("검사 기록: %s" % args.log)

    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
