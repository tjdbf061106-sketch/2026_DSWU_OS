"""EPI Suite 로 끓는점과 녹는점을 받아 각 단계에서 물질의 상태를 살핀다.

EPI Suite 4.11 은 윈도우 화면 프로그램이라 명령줄로는 돌지 않는다. 대신 미국
환경보호청이 같은 4.11 판을 CTS(Chemical Transformation Simulator) 라는 공개
REST 서비스로 제공하고 있어 그쪽에 물어본다. 돌아오는 값은 EPI Suite 가 내는 값과
같은 추정값이고, 응답에 모델 이름과 판 번호가 함께 들어 있어 그대로 기록한다.

보는 것은 두 가지다.

1. 각 화학종의 추정 끓는점과 녹는점.
2. ASKCOS 가 1순위로 권한 온도에서 그 화학종이 고체인지 액체인지 기체인지.

반응 온도가 용매의 끓는점을 넘으면 그 조건은 그대로 쓸 수 없고 환류 장치나 가압이
필요하다. 반대로 반응 온도가 어떤 물질의 녹는점보다 낮으면 그 물질은 고체로 남아
섞이지 않는다. 그런 자리를 찾아 적는다.

한계
----
EPI Suite 값은 실험값이 아니라 분자 구조에서 미는 추정값이다. 특히 녹는점 추정은
끓는점 추정보다 오차가 크다고 알려져 있다. 또 금속이나 수소화물 같은 무기 화학종은
EPI Suite 가 다루는 범위 밖이라 값이 나오지 않거나 믿을 수 없다. 값이 나오지 않은
화학종은 그렇게 적고 상태를 판정하지 않는다. 그리고 이 판정은 순수한 물질 하나를
1 기압에서 보았을 때의 이야기이고, 섞여 있을 때의 끓는점 오름이나 공비 혼합물은
고려하지 않는다.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")

ENDPOINT = "https://qed.epa.gov/cts/rest/epi/run"
KELVIN = 273.15
NEAR_BOILING_MARGIN = 20.0

# 조건 예측이 내놓는 흔한 시약 가운데 EPI Suite 가 다루지 못하는 것들이다.
# 값이 나오더라도 쓰지 않는다.
OUT_OF_SCOPE = {
    "[NaH]": "수소화나트륨은 이온성 수소화물이라 EPI Suite 의 유기물 추정 범위 밖이다.",
    "[Pd]": "팔라듐은 금속이라 EPI Suite 의 추정 범위 밖이다.",
    "[H][H]": "수소 기체는 상온에서 이미 기체이고 EPI Suite 의 추정 범위 밖이다.",
    "[OH-].[Na+]": "수산화나트륨은 이온성 고체라 EPI Suite 의 추정 범위 밖이다.",
    "[OH-].[K+]": "수산화칼륨은 이온성 고체라 EPI Suite 의 추정 범위 밖이다.",
    "[Li]CCCC": "유기리튬 시약은 EPI Suite 의 추정 범위 밖이다.",
}


def canon(smiles: str) -> str:
    """같은 물질을 모델마다 다르게 적으므로 RDKit 표준형으로 맞춘다.

    ASKCOS 는 수소화나트륨을 [NaH] 로, Parrot 은 [H-].[Na+] 로 적는다. 표준형으로
    맞추지 않으면 같은 물질을 두 번 물어보고 표에도 두 번 나온다.
    """
    mol = Chem.MolFromSmiles(smiles)
    return Chem.MolToSmiles(mol) if mol is not None else smiles


def query(smiles: str, pause: float, retries: int = 3):
    """CTS 에 한 화학종을 물어보고 물성 목록을 돌려준다."""
    body = json.dumps(
        {"chemical": smiles, "prop": "boiling_point", "calc": "epi", "run_type": "rest"}
    ).encode("utf-8")
    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "research-client"},
    )
    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.loads(response.read().decode("utf-8")), None
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(pause * (attempt + 2))
    return None, str(last)


def extract(payload):
    """응답에서 물성 이름과 값을 뽑는다."""
    out = {}
    data = (payload or {}).get("data", {})
    for item in data.get("data", []) or []:
        name = item.get("prop")
        value = item.get("data")
        if name is None or value is None:
            continue
        try:
            out[name] = float(value)
        except (TypeError, ValueError):
            continue
    return out, data.get("chemical")


def parrot_top_conditions(path: Path, steps):
    """Parrot 결과에서 단계마다 1순위 용매와 시약을 꺼낸다.

    Parrot 의 CSV 는 반응식을 각 묶음의 첫 줄에만 적으므로 아래로 이어서 채운다.
    공개된 USPTO 설정의 Parrot 은 온도를 예측하지 않는다.
    """
    if not path.exists():
        return {}
    by_reaction = {}
    current = None
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("rxn_smiles"):
                current = row["rxn_smiles"]
            if row.get("top-k") != "top-1" or current is None:
                continue
            by_reaction[current] = [
                canon(row.get(key, "").strip())
                for key in ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")
                if row.get(key, "").strip()
            ]
    out = {}
    for step in steps:
        agents = by_reaction.get(step["forward_reaction_smiles"])
        if agents is not None:
            out[step["forward_step"]] = agents
    return out


def phase_at(temperature_c, melting_c, boiling_c):
    """한 온도에서의 상태를 적는다. 판정할 수 없으면 None 을 돌려준다."""
    if temperature_c is None or melting_c is None or boiling_c is None:
        return None
    if temperature_c < melting_c:
        return "고체"
    if temperature_c > boiling_c:
        return "기체"
    return "액체"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", required=True, type=Path)
    parser.add_argument("--pause", type=float, default=1.5)
    args = parser.parse_args()

    results_dir: Path = args.results_dir
    raw_dir = results_dir / "raw"
    steps = json.loads((raw_dir / "route_reactions.json").read_text(encoding="utf-8"))
    askcos = json.loads((raw_dir / "askcos_raw.json").read_text(encoding="utf-8"))
    names = json.loads((results_dir / "names.json").read_text(encoding="utf-8"))
    name_map = names.get("compounds", names) if isinstance(names, dict) else {}

    def korean(entry):
        if isinstance(entry, dict):
            return entry.get("ko") or entry.get("en")
        return entry if isinstance(entry, str) else None

    # names.json 은 같은 물질을 적는 여러 방식을 모두 같은 이름에 이어 두었다.
    # 표준형으로도 찾을 수 있게 한 벌 더 만든다.
    name_by_canon = {}
    for raw, entry in name_map.items():
        label = korean(entry)
        if label:
            name_by_canon.setdefault(canon(raw), label)

    def label_of(smiles: str):
        return korean(name_map.get(smiles)) or name_by_canon.get(canon(smiles))

    def key_for(smiles: str) -> str:
        """같은 물질을 한 줄로 모으기 위한 열쇠.

        수소화나트륨을 ASKCOS 는 [NaH] 로, Parrot 은 [H-].[Na+] 로 적는데 이 둘은
        RDKit 표준형으로도 하나가 되지 않는다. 공유 결합으로 적은 것과 이온 한 쌍으로
        적은 것이 구조로는 다르기 때문이다. names.json 이 두 표기를 같은 이름에
        이어 두었으므로, 이름을 알 수 있으면 이름을 열쇠로 쓴다.
        """
        return label_of(smiles) or canon(smiles)

    out_of_scope = {}
    for raw, reason in OUT_OF_SCOPE.items():
        out_of_scope[key_for(raw)] = reason

    # 1 단계: 단계별로 ASKCOS 1순위 조건과 그 온도를 꺼낸다.
    top_conditions = {}
    for record in askcos:
        entries = record.get("response") or []
        if not entries:
            continue
        best = entries[0]
        temperature_k = best.get("temperature")
        top_conditions[record["forward_step"]] = {
            "temperature_celsius": (
                round(temperature_k - KELVIN, 2) if temperature_k is not None else None
            ),
            "agents": [
                canon(a["smi_or_name"])
                for a in best.get("agents", [])
                if a.get("role") != "REACTANT"
            ],
            "reactants": [
                canon(a["smi_or_name"])
                for a in best.get("agents", [])
                if a.get("role") == "REACTANT"
            ],
            "score": best.get("score"),
        }

    # 2 단계: 물어볼 화학종을 모은다. 같은 물질이 여러 표기로 들어오므로 열쇠로 묶고
    # 표기들은 따로 모아 둔다.
    wanted = {}

    def remember(raw: str, role: str) -> None:
        entry = wanted.setdefault(key_for(raw), {"roles": set(), "written_as": set()})
        entry["roles"].add(role)
        entry["written_as"].add(raw)

    for step in steps:
        for smiles in step["reactants"]:
            remember(smiles, "반응물")
        remember(step["product"], "생성물")
        for smiles in step.get("atom_balance_check", {}).get("expected_byproducts", []) or []:
            remember(smiles, "부산물")
    for info in top_conditions.values():
        for smiles in info["agents"]:
            remember(smiles, "용매·시약")

    parrot = parrot_top_conditions(raw_dir / "parrot_raw.csv", steps)
    for agents in parrot.values():
        for smiles in agents:
            remember(smiles, "용매·시약")

    print(f"화학종 {len(wanted)} 개의 물성을 EPI Suite 에 물어본다.", flush=True)

    properties = {}
    model_version = None
    for index, key in enumerate(sorted(wanted), start=1):
        roles = sorted(wanted[key]["roles"])
        written_as = sorted(wanted[key]["written_as"])
        # 질의에는 표기 가운데 하나만 쓴다. 가장 짧은 것을 고른다.
        smiles = min(written_as, key=len)
        if key in out_of_scope:
            properties[key] = {
                "smiles": smiles,
                "written_as": written_as,
                "name": label_of(smiles) or smiles,
                "roles": roles,
                "in_scope": False,
                "out_of_scope_reason": out_of_scope[key],
                "melting_point_celsius": None,
                "boiling_point_celsius": None,
            }
            print(f"  [{index}/{len(wanted)}] {(label_of(smiles) or smiles)[:40]:<40s} 범위 밖", flush=True)
            continue

        payload, error = query(smiles, args.pause)
        values, canonical = extract(payload)
        if model_version is None and payload:
            model_version = (
                payload.get("metaInfo", {}).get("modelVersion")
                or payload.get("metaInfo", {}).get("metaInfo", {}).get("modelVersion")
            )
        properties[key] = {
            "smiles": smiles,
            "written_as": written_as,
            "canonical_smiles_used_by_service": canonical,
            "name": label_of(smiles) or smiles,
            "roles": roles,
            "in_scope": True,
            "request_error": error,
            "melting_point_celsius": round(values["melting_point"], 2)
            if "melting_point" in values
            else None,
            "boiling_point_celsius": round(values["boiling_point"], 2)
            if "boiling_point" in values
            else None,
            "vapour_pressure_mmhg": round(values["vapor_press"], 6)
            if "vapor_press" in values
            else None,
            "water_solubility_mg_per_l": round(values["water_sol"], 3)
            if "water_sol" in values
            else None,
            "log_kow": round(values["kow_no_ph"], 3) if "kow_no_ph" in values else None,
        }
        mp = properties[key]["melting_point_celsius"]
        bp = properties[key]["boiling_point_celsius"]
        print(
            f"  [{index}/{len(wanted)}] {(label_of(smiles) or smiles)[:40]:<40s} "
            f"녹는점 {mp} °C, 끓는점 {bp} °C",
            flush=True,
        )
        time.sleep(args.pause)

    # 3 단계: 단계별 온도에서의 상태와 눈여겨볼 점.
    step_views = []
    concerns = []
    for step in steps:
        number = step["forward_step"]
        info = top_conditions.get(number, {})
        temperature = info.get("temperature_celsius")
        # 어느 모델이 내놓은 화학종인지 함께 적는다. 두 모델이 서로 다른 용매를 권할
        # 때, 한쪽 용매를 다른 쪽 온도에서 쓰면 끓어버리는 경우를 찾기 위해서다.
        proposed = {}
        for smiles in info.get("agents", []):
            proposed.setdefault(key_for(smiles), set()).add("ASKCOS")
        for smiles in parrot.get(number, []):
            proposed.setdefault(key_for(smiles), set()).add("Parrot")
        for smiles in list(step["reactants"]) + [step["product"]]:
            proposed.setdefault(key_for(smiles), set()).add("경로")

        rows = []
        for key, sources in proposed.items():
            record = properties.get(key)
            if record is None:
                continue
            mp = record["melting_point_celsius"]
            bp = record["boiling_point_celsius"]
            state = phase_at(temperature, mp, bp)
            margin = (
                round(bp - temperature, 2)
                if (bp is not None and temperature is not None)
                else None
            )
            is_solvent = "용매·시약" in record["roles"]
            rows.append(
                {
                    "smiles": record["smiles"],
                    "name": record["name"],
                    "proposed_by": sorted(sources),
                    "roles": record["roles"],
                    "in_scope": record["in_scope"],
                    "melting_point_celsius": mp,
                    "boiling_point_celsius": bp,
                    "state_at_step_temperature": state,
                    "degrees_below_boiling": margin,
                }
            )

            source_note = (
                "ASKCOS 와 Parrot 이 모두 권했다"
                if sources >= {"ASKCOS", "Parrot"}
                else f"{'·'.join(sorted(sources))} 가 권했다"
            )
            if state == "기체" and is_solvent:
                concerns.append(
                    {
                        "forward_step": number,
                        "name": record["name"],
                        "proposed_by": sorted(sources),
                        "kind": "끓음",
                        "severity": "높음",
                        "detail": (
                            f"{number}단계 권장 온도 {temperature} °C 는 {record['name']} 의 "
                            f"추정 끓는점 {bp} °C 보다 {round(temperature - bp, 2)} °C 높다. "
                            f"이 용매는 {source_note}. 온도는 ASKCOS 값이므로, 이 조합을 그대로 "
                            "쓰려면 환류 장치를 달거나 온도를 끓는점 아래로 낮춰야 한다."
                        ),
                    }
                )
            elif (
                state == "액체"
                and is_solvent
                and margin is not None
                and margin < NEAR_BOILING_MARGIN
            ):
                concerns.append(
                    {
                        "forward_step": number,
                        "name": record["name"],
                        "proposed_by": sorted(sources),
                        "kind": "끓는점 근처",
                        "severity": "중간",
                        "detail": (
                            f"{number}단계 권장 온도 {temperature} °C 가 {record['name']} 의 "
                            f"추정 끓는점 {bp} °C 보다 {margin} °C 낮을 뿐이다. 온도가 조금만 "
                            "올라가도 끓기 시작한다."
                        ),
                    }
                )
            elif state == "고체" and not is_solvent:
                concerns.append(
                    {
                        "forward_step": number,
                        "name": record["name"],
                        "proposed_by": sorted(sources),
                        "kind": "순물질로는 고체",
                        "severity": "낮음",
                        "detail": (
                            f"{record['name']} 의 추정 녹는점은 {mp} °C 로 {number}단계 권장 "
                            f"온도 {temperature} °C 보다 높다. 순수한 상태로는 그 온도에서 "
                            "고체라는 뜻이다. 반응은 용매에 녹여 하므로 이것만으로 막히지는 "
                            "않지만, 이 온도에서 녹을 만큼 용해도가 있는지 확인해야 한다."
                        ),
                    }
                )

        step_views.append(
            {
                "forward_step": number,
                "unique_reaction_id": step["unique_reaction_id"],
                "supported_reaction_class": step.get("supported_reaction_class"),
                "askcos_top_temperature_celsius": temperature,
                "species": rows,
            }
        )

    payload = {
        "source": "EPI Suite 4.11 (미국 환경보호청 CTS REST 서비스)",
        "endpoint": ENDPOINT,
        "model_version_reported": model_version,
        "why_rest": (
            "내려받은 EPI Suite 4.11 은 화면 프로그램이라 명령줄에서 돌릴 수 없었다. "
            "같은 4.11 판을 환경보호청이 REST 로 제공하고 있어 그쪽을 썼다."
        ),
        "temperature_source": (
            "ASKCOS 가 단계마다 1순위로 권한 조건의 온도. 공개된 USPTO 설정의 Parrot 은 "
            "온도를 예측하지 않으므로, Parrot 이 권한 용매도 이 온도에서 평가했다."
        ),
        "near_boiling_margin_celsius": NEAR_BOILING_MARGIN,
        "limitations": (
            "EPI Suite 값은 구조에서 민 추정값이고 녹는점 추정 오차가 특히 크다. "
            "무기 화학종은 추정 범위 밖이라 상태를 판정하지 않았다. 순수한 물질 하나를 "
            "1 기압에서 본 것이라 혼합물의 끓는점 오름은 고려하지 않았다."
        ),
        "species": list(properties.values()),
        "steps": step_views,
        "concerns": concerns,
    }

    out_path = raw_dir / "episuite_results.json"
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"\n{out_path} 에 기록했다.")
    print(f"  눈여겨볼 점 {len(concerns)} 건")
    for item in concerns:
        print(f"    {item['forward_step']}단계 [{item['kind']}] {item['name']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
