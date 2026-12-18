# 하네스 비교 증거

같은 `SKILL.md`와 같은 근거 자료를 OpenCode 1.19.6 에 주고 보고서를 만들게 한 결과다.
비교 내용은 보고서 12절과 `raw/harness_comparison.json` 에 있다.

| 파일 | 내용 |
|---|---|
| `opencode_report.md` | OpenCode 가 만든 보고서 본문 |
| `opencode_generation_log.json` | 절마다 쓴 모델·토큰·근거 해시 |
| `opencode.json` | OpenCode 에서 Solar Pro 4 를 쓰기 위한 설정 |

`opencode.json` 은 키 값을 담지 않는다. `{env:BAZE_API_KEY}` 로 환경 변수를 가리킬 뿐이다.

실행한 방법은 다음과 같다. 원래 결과 폴더를 건드리지 않도록 사본에서 돌렸고,
`skill/` 과 `results/<이름>/` 만 복사한 뒤 `report/` 는 지우고 시작했다.

```
opencode run --pure --auto -m baze/solar-pro4 "skill/SKILL.md 를 읽어라. ..."
```

OpenCode 는 `SKILL.md` 만 읽고 보고서 생성, 그림 생성, 수치 점검, DOCX 변환을 스스로
찾아 실행했다. `check_numbers.py` 도 통과했다(수치 217개, 근거를 찾지 못한 수치 0개).
