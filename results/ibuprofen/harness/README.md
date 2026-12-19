# 하네스 비교 증거

같은 `SKILL.md`와 같은 근거 자료를 OpenCode 1.19.6 에 주고 보고서를 만들게 한 결과다.
비교 내용은 보고서 12절과 `raw/harness_comparison.json` 에 있다.

**두 번 돌렸다.** 1차는 수율을 넣기 전 판, 2차는 수율을 넣은 현재 판이다.
보고서 12절의 표와 수치는 2차 기준이다.

| 파일 | 내용 |
|---|---|
| `opencode_report.md` | 1차에서 OpenCode 가 만든 보고서 본문 |
| `opencode_generation_log.json` | 1차의 절마다 쓴 모델·토큰·근거 해시 |
| `opencode.json` | 1차 설정. BAZE API Gateway 경유 |
| `opencode_report_run2.md` | 2차에서 OpenCode 가 만든 보고서 본문 |
| `opencode_generation_log_run2.json` | 2차의 절마다 쓴 모델·토큰·근거 해시 |
| `opencode_run2.json` | 2차 설정. Upstage 직접 호출 |

설정 파일은 어느 쪽도 키 값을 담지 않는다. `{env:BAZE_API_KEY}` 또는
`{env:UPSTAGE_API_KEY}` 로 환경 변수를 가리킬 뿐이다. 2차에서 제공자를 바꾼 것은
1차에 쓴 게이트웨이의 이번 달 크레딧이 모두 소진됐기 때문이고, 모델은 두 번 다
Solar Pro 4 로 같다.

원래 결과 폴더를 건드리지 않도록 두 번 다 사본에서 돌렸다. `skill/` 과
`results/<이름>/` 만 복사한 뒤 `report/` 와 `harness/` 는 지우고 시작했다.

```
# 1차
opencode run --pure -m baze/solar-pro4 "skill/SKILL.md 를 읽어라. ..."

# 2차
opencode run --pure -m upstage/solar-pro4 "Read the file ./skill/SKILL.md in this
working directory ... Follow its procedure to produce the Korean synthesis report
from the evidence already present under ./results/ibuprofen ..."
```

2차의 프롬프트를 영어로 바꾼 이유는, 한국어로 `skill/SKILL.md` 를 가리키자 OpenCode 가
그것을 설치된 스킬 이름으로 보고 작업 폴더 밖의 전역 스킬 디렉터리를 열려다 권한이
거부돼 멈췄기 때문이다. 작업 폴더 안의 파일임을 분명히 적어 해결했다.

두 번 다 OpenCode 는 `SKILL.md` 만 읽고 보고서 생성, 그림 생성, 수치 점검, DOCX 변환을
스스로 찾아 실행했다. 1차는 `check_numbers.py` 를 통과했다(수치 217개, 미확인 0개).

**두 번 다 쪽수를 세는 대목에서 갈렸다.** 1차는 DOCX 를 PDF 읽는 도구로 열어 39쪽이라는
값을 얻었고(실제 18쪽), 2차는 Word 호출을 PowerShell 한 줄로 짜다 따옴표에서 거듭 막혀
쪽수를 끝내 확인하지 못했다. 두 번 다 `SKILL.md` 가 비워 둔 자리였고, 지금은
`skill/scripts/page_count.ps1` 한 줄 호출로 바꿔 두었다.
