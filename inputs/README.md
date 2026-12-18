# 입력 폴더

대상 물질의 재현 가능한 입력을 보관한다.

| 파일 | 내용 |
|---|---|
| [`ibuprofen.json`](ibuprofen.json) | **이번 실행에 쓴 실제 입력** |
| [`target.example.json`](target.example.json) | 새 물질을 추가할 때 복사할 형식 예시 |

각 대상 물질은 JSON 파일 하나로 저장한다. 최소 필드는 `target_id`, `name`, `smiles`,
`selection_rationale`이다. 실행 전에 RDKit으로 SMILES 유효성을 확인한다.
