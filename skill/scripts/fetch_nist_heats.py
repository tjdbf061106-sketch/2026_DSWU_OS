"""NIST Chemistry WebBook 에서 기체 상태 표준 생성 엔탈피를 받아 적는다.

MOPAC 의 PM7 생성 엔탈피가 얼마나 맞는지 확인하려면 비교할 실험값이 있어야 한다.
그 값을 사람이 외워서 적으면 틀려도 알 수 없으므로, 공개된 WebBook 페이지에서
직접 받아 출처와 함께 저장한다.

받아 적는 값은 각 화학종 페이지의 "Gas phase thermochemistry data" 표에 있는
ΔfH°gas 중 첫 번째 행이다. WebBook 은 같은 값을 여러 문헌에서 싣고 있고 첫 행은
대체로 CODATA 또는 종설 검토값이다. 어느 문헌인지도 함께 적는다.

수소 분자처럼 홑원소 물질의 기준 상태는 정의상 0 이다. WebBook 이 0 을 싣지 않는
경우가 있어 그런 화학종은 정의값으로 적고 그 사실을 기록한다.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

WEBBOOK = "https://webbook.nist.gov/cgi/cbook.cgi?ID={cas}&Units=SI&Mask=1"

# 경로에 나오는 화학종과, 작용기가 겹쳐 검증에 쓸 만한 화학종을 함께 모았다.
SPECIES = [
    ("[H][H]", "C1333740", "수소", "dihydrogen", "element"),
    ("O", "C7732185", "물", "water", "route"),
    ("F", "C7664393", "플루오린화수소", "hydrogen fluoride", "route"),
    ("O=C=O", "C124389", "이산화탄소", "carbon dioxide", "route"),
    ("CCO", "C64175", "에탄올", "ethanol", "route"),
    ("C", "C74828", "메테인", "methane", "check"),
    ("CC", "C74840", "에테인", "ethane", "check"),
    ("CCC", "C74986", "프로페인", "propane", "check"),
    ("CC(C)C", "C75285", "아이소뷰테인", "isobutane", "check"),
    ("c1ccccc1", "C71432", "벤젠", "benzene", "check"),
    ("Cc1ccccc1", "C108883", "톨루엔", "toluene", "check"),
    ("CC(C)=O", "C67641", "아세톤", "acetone", "check"),
    ("CC(=O)O", "C64197", "아세트산", "acetic acid", "check"),
    ("CCOC(C)=O", "C141786", "아세트산 에틸", "ethyl acetate", "check"),
]

# ΔfH°gas 행에서 값, 오차, 단위, 출처 링크 글자를 뽑는다.
ROW_RE = re.compile(
    r"&#916;<sub>f</sub>H&deg;<sub>gas</sub></td>"
    r"<td[^>]*>\s*(-?[\d.]+)\s*(?:&plusmn;\s*([\d.]+))?\s*</td>"
    r"<td[^>]*>\s*(kJ/mol)\s*</td>"
    r".*?<td[^>]*><a href=\"#ref-\d+\">([^<]+)</a>",
    re.S,
)

KJ_PER_KCAL = 4.184


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--pause", type=float, default=1.0, help="요청 사이 대기 초")
    args = parser.parse_args()

    records = []
    for smiles, cas, name_ko, name_en, role in SPECIES:
        url = WEBBOOK.format(cas=cas)
        try:
            text = fetch(url)
        except Exception as exc:  # noqa: BLE001
            print(f"  {name_ko}: 받지 못했다 ({exc})")
            records.append(
                {
                    "smiles": smiles,
                    "name_ko": name_ko,
                    "name_en": name_en,
                    "role": role,
                    "webbook_url": url,
                    "value_kj_per_mol": None,
                    "note": f"페이지를 받지 못했다: {exc}",
                }
            )
            time.sleep(args.pause)
            continue

        match = ROW_RE.search(text)
        if match:
            value = float(match.group(1))
            uncertainty = float(match.group(2)) if match.group(2) else None
            reference = match.group(4).strip()
            note = None
        elif role == "element":
            value, uncertainty, reference = 0.0, 0.0, "정의"
            note = "홑원소 물질의 기준 상태이므로 생성 엔탈피는 정의상 0 이다."
        else:
            value = uncertainty = reference = None
            note = "이 페이지의 기체 상태 열화학 표에서 ΔfH°gas 를 찾지 못했다."

        records.append(
            {
                "smiles": smiles,
                "name_ko": name_ko,
                "name_en": name_en,
                "role": role,
                "cas_registry_id": cas,
                "webbook_url": url,
                "value_kj_per_mol": value,
                "uncertainty_kj_per_mol": uncertainty,
                "value_kcal_per_mol": round(value / KJ_PER_KCAL, 3) if value is not None else None,
                "reference": reference,
                "note": note,
            }
        )
        shown = f"{value} kJ/mol" if value is not None else "없음"
        print(f"  {name_ko:<12s} {shown}  ({reference})")
        time.sleep(args.pause)

    payload = {
        "source": "NIST Chemistry WebBook, SRD 69",
        "source_url": "https://webbook.nist.gov/chemistry/",
        "quantity": "기체 상태 표준 생성 엔탈피 (ΔfH°gas, 298.15 K)",
        "selection_rule": "각 페이지의 기체 상태 열화학 표에서 ΔfH°gas 첫 번째 행을 썼다.",
        "retrieved_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "species": records,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    found = sum(1 for r in records if r["value_kj_per_mol"] is not None)
    print(f"\n{found}/{len(records)} 개를 {args.out} 에 기록했다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
