# 이부프로펜 합성 보고서

## 요약

이부프로펜 합성 경로는 네 단계로 구성되며 출발 물질에 목표 물질이 포함되지 않는다. 조건 모델 상위 1순위 성분의 공통 부분은 각 단계별로 수소화나트륨, 수산화칼륨과 에탄올, 에탄올과 팔라듐, 수산화나트륨이다.

수율 적용 판정 결과 적용 가능한 단계가 없어 수율로 경로를 순위 매기지 않는다. SynthEx는 세 전략을 검토했고 두 단계 경로는 매우 높음, 한 단계 경로 두 개는 각각 높음과 매우 높음으로 평가되었다.

## 1. 선택한 물질과 이유

목표 물질은 이부프로펜(`CC(C)Cc1ccc(cc1)C(C)C(=O)O`)이다. AiZynthFinder 기본 설정 탐색에서 이부프로펜은 ZINC 재고에 등재되어 있지 않아 재고로 바로 완결되지 않았다. 따라서 재고 보충이나 탐색 설정 변경 없이 다단계 경로를 얻을 수 있는 사례로 다루어졌다.

기본 설정 탐색에서는 `uspto` 정책과 ZINC 재고를 사용해 100회 반복, 120초 제한으로 탐색을 수행했다. 그 결과 정책 점수가 0.975인 경로가 최상위로 탐색되었고, 이 경로는 4단계로 구성되었다. 상위 경로의 전구체는 4'-플루오로이소뷰티로페논(`CC(C)C(=O)c1ccc(F)cc1`)과 다이에틸 메틸말로네이트(`CCOC(=O)C(C)C(=O)OCC`)였다.

채택한 탐색은 AiZynthFinder 4.4.1에서 같은 정책과 재고, 반복 횟수, 시간 제한을 사용했으며 최대 변환 횟수 6, 시드 20261217을 적용했다. 이 탐색에서는 총 127개 경로가 생성되었고 1개 경로가 해결되었으며, 재고로 해결된 다단계 경로는 1개였다. 내보낸 경로는 10개였고 카탈로그 항목은 없었다.

이부프로펜을 선택한 이유는 AiZynthFinder 기본 설정에서 재고로 완결되는 4단계 경로가 최상위로 탐색되었고, 목표 분자가 ZINC 재고에 없어 재고 보충이나 탐색 설정 변경 없이 다단계 경로를 얻을 수 있었기 때문이다.

## 2. 합성 경로

![그림 1. AiZynthFinder가 채택한 정방향 합성 경로](figures/fig1_route.png){width=15}

표 1. 단계별 반응

| 단계 | 반응 유형 | 전구체 | 생성물 | 정책 확률 | 전구체 재고 |
|---|---|---|---|---|---|
| 1 | 말로네이트 음이온의 방향족 치환(아릴화) | 4'-플루오로이소뷰티로페논 + 다이에틸 메틸말로네이트 | 다이에틸 2-메틸-2-[4-(2-메틸프로판오일)페닐]말로네이트 | 0.0452 | 4'-플루오로이소뷰티로페논: ZINC; 다이에틸 메틸말로네이트: ZINC |
| 2 | 말로네이트 다이에스터의 선택적 단일 가수분해 | 다이에틸 2-메틸-2-[4-(2-메틸프로판오일)페닐]말로네이트 | 3-에톡시-2-메틸-2-[4-(2-메틸프로판오일)페닐]-3-옥소프로판산 | 0.009 | 다이에틸 2-메틸-2-[4-(2-메틸프로판오일)페닐]말로네이트: 앞 단계 생성물 |
| 3 | 아릴 케톤의 메틸렌으로의 환원(탈산소) | 3-에톡시-2-메틸-2-[4-(2-메틸프로판오일)페닐]-3-옥소프로판산 | 3-에톡시-2-메틸-2-[4-(2-메틸프로필)페닐]-3-옥소프로판산 | 0.0325 | 3-에톡시-2-메틸-2-[4-(2-메틸프로판오일)페닐]-3-옥소프로판산: 앞 단계 생성물 |
| 4 | 탈카르복실화 및 잔여 에스터 제거 | 3-에톡시-2-메틸-2-[4-(2-메틸프로필)페닐]-3-옥소프로판산 | 이부프로펜 | 0.0009 | 3-에톡시-2-메틸-2-[4-(2-메틸프로필)페닐]-3-옥소프로판산: 앞 단계 생성물 |

1단계에서는 다이에틸 메틸말로네이트의 두 에스터 사이 탄소에 염기로 음이온을 만들고, 이 음이온이 4'-플루오로이소뷰티로페논의 플루오린이 붙은 탄소를 공격한다. 형식적으로 C-F 결합이 끊어지고 C-C 결합이 생기며, 파라 위치의 케톤이 음전하를 안정화한다. 플루오린화수소가 염기에 붙잡혀 빠지면서 F1 H1이 줄어든다.

2단계에서는 두 개의 에틸 에스터 중 하나만 가수분해되어 카르복실산이 된다. 에틸기 하나가 빠지고 그 자리에 수소가 들어오므로 형식적으로 C2H4가 줄어든다. 남은 에스터는 다음 단계까지 유지된다.

3단계에서는 아릴 케톤의 C=O가 CH2로 바뀌어 이소뷰틸기가 완성된다. 산소 하나가 빠지고 수소 둘이 더해진다. 벤질 위치의 케톤이라 수소화 분해가 잘 일어나는 자리다.

4단계에서는 남아 있던 에틸 에스터가 가수분해되고 생성된 이중 카르복실산에서 이산화탄소 하나가 빠지면서 이부프로펜이 된다. 형식적으로 CO2와 C2H4가 함께 줄어든다.

AiZynthFinder가 적용한 템플릿의 라벨은 네 단계 모두 `0.0 Unrecognized`였다. 즉 모델은 경로를 제시했지만 반응 유형은 알려주지 않았다. 아래 분류는 각 단계의 구조 변화를 사람이 검토해 붙인 해석이며, 모델이 출력한 값이 아니다. 해석의 근거가 되는 원자 수지는 RDKit으로 확인했다.

역합성 반응 SMILES는 부산물을 기록하지 않으므로, 기록된 원자 수지 자체는 맞지 않는 것이 정상이다. 줄어든 원자가 해당 반응 유형이 내놓을 부산물과 일치하는지를 대신 확인했다.

## 3. 두 번째 경로 모델과의 비교

표 2. SynthEx가 제안한 경로

| 경로 | 전략 | 단계 수 | 실행 가능성 평가 | 가장 큰 위험 요소 |
|---|---|---|---|---|
| 경로 1 | 1-(4-이소부틸페닐)에탄올의 팔라듐 촉매 카르보닐화를 통한 알파-메틸 카르복실산 부분 구축 | 2 | 매우 높음 | 고압 CO 취급에 특수 오토클레이브 장비가 필요함 |
| 경로 2 | 4-이소부틸페닐아세트산 유도체의 강한 염기와 아이오딘화 메틸을 이용한 알파-메틸화로 프로피온산 곁사슬 형성 | 1 | 높음 | O-알킬화로 메틸 에스터가 생성될 수 있음 |
| 경로 3 | 2-(4-이소부틸페닐)아크릴산의 비대칭 수소화를 통한 입체중심과 카르복실산기 형성 | 1 | 매우 높음 | 수소화 중 전환율 부족 또는 낮은 거울상 이성질체 과잉률 |

SynthEx는 세 경로를 제안했고, AiZynthFinder는 네 단계로 이루어진 다른 경로를 채택했다. AiZynthFinder의 경로는 말로네이트 음이온의 방향족 치환, 말로네이트 다이에스터의 선택적 단일 가수분해, 아릴 케톤의 메틸렌으로의 환원, 탈카르복실화 및 잔여 에스터 제거로 구성된다. 두 모델이 서로 다른 경로를 낸 이유는 전략 설계 방식이 다르기 때문이다. SynthEx는 카르보닐화, 알파-메틸화, 비대칭 수소화라는 세 가지 전략을 각각 독립된 경로로 전개했고, AiZynthFinder는 말로네이트 기반 구축과 탈산소·탈카르복실화 단계를 조합한 단일 경로를 선택했다.

SynthEx의 경로 3은 비대칭 촉매를 실제로 적용한 경로다. 이 경로는 2-(4-이소부틸페닐)아크릴산의 비대칭 수소화로 입체중심을 형성하며, 실행 가능성 평가는 매우 높음이다. 경로 1과 경로 2는 비대칭 촉매를 사용하지 않았고, 각각 라세미 이부프로펜 합성에 적합하다. 경로 1에서는 케톤 환원 단계에 Noyori 비대칭 수소화를 적용하면 덱시부프로펜(S-이부프로펜)의 광학 활성 알코올을 얻을 수 있다고 제시되었다. 경로 2에서는 Evans 키랄 보조제 또는 Ru-BINAP를 이용한 비대칭 수소화로 알파-입체중심을 직접 설정할 수 있다고 제시되었다.

## 4. 합성 조건

표 3. 단계별 조건 후보 상위 3개

| 단계 | 모델 | 순위 | 성분 | 온도(°C) | 점수 | 검토 필요 사항 |
|---|---|---|---|---|---|---|
| 1 | ASKCOS | 1 | THF + 수소화나트륨 | 19.55 | 0.02273 | 없음 |
| 1 | ASKCOS | 2 | 물 + DMSO + 수소화나트륨 | 36.47 | 0.01022 | 수소화물과 물이 한 후보에 있다. 수소화물이 물과 반응해 H2를 내며 소모된다. |
| 1 | ASKCOS | 3 | 물 + THF + 수소화나트륨 | 23.44 | 0.00654 | 수소화물과 물이 한 후보에 있다. 수소화물이 물과 반응해 H2를 내며 소모된다. |
| 1 | Parrot | 1 | 용매1: DMF, 시약1: 수소화나트륨 | 예측하지 않음 | -1.9308 | 없음 |
| 1 | Parrot | 2 | 용매1: 톨루엔, 시약1: 수소화나트륨 | 예측하지 않음 | -3.3753 | 없음 |
| 1 | Parrot | 3 | 용매1: DMF, 시약1: 물, 시약2: 수소화나트륨 | 예측하지 않음 | -3.3968 | 없음 |
| 2 | ASKCOS | 1 | 에탄올 + 물 + 수산화칼륨 | 39.04 | 0.02267 | 없음 |
| 2 | ASKCOS | 2 | 에탄올 + 수산화칼륨 | 46.43 | 0.01739 | 없음 |
| 2 | ASKCOS | 3 | 에탄올 + 수산화나트륨 | 45.74 | 0.01695 | 없음 |
| 2 | Parrot | 1 | 용매1: 에탄올, 시약1: 수산화칼륨 | 예측하지 않음 | -1.4744 | 없음 |
| 2 | Parrot | 2 | 용매1: 에탄올, 시약1: 수산화나트륨 | 예측하지 않음 | -1.8527 | 없음 |
| 2 | Parrot | 3 | 용매1: 에탄올, 시약1: 염화수소(염산), 시약2: 수산화나트륨 | 예측하지 않음 | -3.4167 | 없음 |
| 3 | ASKCOS | 1 | 에탄올 + 수소 기체 + 팔라듐 | 42.60 | 0.08648 | 없음 |
| 3 | ASKCOS | 2 | 수소 기체 + 팔라듐 | 53.54 | 0.05463 | 없음 |
| 3 | ASKCOS | 3 | 수소 기체 | 61.26 | 0.02371 | 없음 |
| 3 | Parrot | 1 | 촉매1: 팔라듐, 용매1: 에탄올 | 예측하지 않음 | -1.8676 | 없음 |
| 3 | Parrot | 2 | 용매1: 트라이플루오로아세트산(TFA), 시약1: 트라이에틸실레인 | 예측하지 않음 | -1.9951 | 없음 |
| 3 | Parrot | 3 | 촉매1: 팔라듐, 용매1: 에탄올, 시약1: 수소 기체 | 예측하지 않음 | -2.6408 | 없음 |
| 4 | ASKCOS | 1 | 수산화나트륨 | 86.36 | 0.02240 | 없음 |
| 4 | ASKCOS | 2 | 염화수소(염산) | 55.03 | 0.02220 | 없음 |
| 4 | ASKCOS | 3 | 물 + 수산화나트륨 | 70.82 | 0.01605 | 없음 |
| 4 | Parrot | 1 | 용매1: 에탄올, 시약1: 수산화나트륨 | 예측하지 않음 | -2.8336 | 없음 |
| 4 | Parrot | 2 | 용매1: 에틸렌글라이콜, 시약1: 물, 시약2: 수산화칼륨 | 예측하지 않음 | -2.9682 | 없음 |
| 4 | Parrot | 3 | 용매1: 에틸렌글라이콜, 시약1: 수산화나트륨 | 예측하지 않음 | -3.0477 | 없음 |

![그림 2. 단계별 1순위 조건 성분의 구조](figures/fig2_conditions.png){width=15}

두 조건 모델은 1단계에서 수소화나트륨, 2단계에서 수산화칼륨과 에탄올, 3단계에서 에탄올과 팔라듐, 4단계에서 수산화나트륨을 각각 1순위 성분으로 공통 제시했다.

ASKCOS의 1단계 2순위와 3순위 후보는 수소화물과 물이 같은 후보에 들어 있다. 수소화물이 물과 반응해 H2를 내며 소모되므로 이 조합은 검토가 필요하다.

Parrot은 온도를 예측하지 않는다. ASKCOS 점수와 Parrot 점수는 모두 수율이 아니다.

## 5. 산출율(수율)

표 4. 단계별 수율 예측

| 단계 | USPTO gram(%) | USPTO mg(%) | 무작위 대조(%) | B-H 원시(%) | DRFP 원시 출력(%) | 보고 수율(%) |
|---|---|---|---|---|---|---|
| 1 | 67.57 | 40.17 | 57.09 | 23.80 | 39.47 | 53.87 |
| 2 | 77.98 | 74.15 | 57.03 | 32.29 | 37.47 | 76.06 |
| 3 | 76.14 | 66.08 | 57.01 | 29.81 | 41.70 | 71.11 |
| 4 | 80.07 | 77.02 | 57.01 | 35.97 | 28.82 | 78.54 |

보고한 수율은 USPTO 체크포인트에서 나왔다. 이 체크포인트는 반응 부류에 묶여 있지 않고, AiZynthFinder가 USPTO 템플릿 정책으로 이 경로를 찾았으므로 입력이 같은 출처에서 나온다. gram과 milligram 두 저울 모델을 따로 돌렸고 보고 수율은 둘의 평균이다.

무작위 대조 열은 반응식을 뒤섞어 학습한 체크포인트의 출력이다. 이 체크포인트는 R²가 0 언저리여서 입력이 달라져도 거의 같은 값을 내놓는다. gram 모델의 무작위 대조 R²는 -0.0004, milligram 모델은 0.0002이다. 진짜 모델은 단계마다 크게 달라진다. gram 모델의 예측 폭은 12.5%p, milligram 모델은 36.85%p인 반면 무작위 대조 폭은 각각 0.27%p와 0.08%p이다. 이 차이로 신호가 있다는 근거를 삼는다.

전체 수율은 단계 예측을 곱한 값이다. gram 모델은 32.12%, milligram 모델은 15.16%, 두 모델 평균은 22.88%이며 무작위 대조를 곱한 값은 10.58%이다. 단계마다 R²가 0.12~0.20으로 낮아 네 단계를 곱하면 불확실성이 단계 하나보다 커진다. 따라서 전체 수율은 범위로 읽어야 하고 실험 수율로 받아들이면 안 된다.

Buchwald-Hartwig 체크포인트와 DRFP 회귀는 이 경로에 쓸 수 없다. 표의 B-H 원시 열과 DRFP 원시 출력 열은 그 두 모델의 영역 밖 진단값이지 수율이 아니다. DRFP 진단값에서 학습 반응과의 최근접 유사도는 0.0403~0.0809, 나무 간 표준편차는 27.86~31.84%p로 나타나 이 경로가 학습 분포 밖에 있음을 뒷받침한다. 수율로 경로 순위를 매기지 않았다. 이 값은 실험으로 측정한 수율이 아니라 예측값이다.

## 6. 합성 실험에 대한 결론

표 5. 단계별 권장 조건과 예측 수율

| 단계 | 반응 유형 | 권장 조건(ASKCOS 1순위) | 온도(°C) | 예측 수율(%) |
|---|---|---|---|---|
| 1 | 말로네이트 음이온의 방향족 치환(아릴화) | THF + 수소화나트륨 | 19.55 | 53.87 |
| 2 | 말로네이트 다이에스터의 선택적 단일 가수분해 | 에탄올 + 물 + 수산화칼륨 | 39.04 | 76.06 |
| 3 | 아릴 케톤의 메틸렌으로의 환원(탈산소) | 에탄올 + 수소 기체 + 팔라듐 | 42.60 | 71.11 |
| 4 | 탈카르복실화 및 잔여 에스터 제거 | 수산화나트륨 | 86.36 | 78.54 |

이 경로의 단계별 예측 수율은 USPTO 체크포인트로 구했으며, 전체 수율도 계산되었다. 전체 수율은 USPTO gram 모델 32.12%, USPTO milligram 모델 15.16%, 두 모델 평균 22.88%, 무작위 대조 10.58%로 제시되었다. 다만 이 값들은 실험 측정값이 아니며, 각 단계의 R²가 낮아 단일 값이 아니라 범위로 읽어야 한다.

이 경로에서는 각 단계의 반응 유형과 ASKCOS 1순위 권장 조건, 온도가 정해졌다. 반면 단계별 예측 수율은 보고 수율로 옮겨 적었으나, 이는 실제 실험 결과가 아니라 모델 예측값이므로 실험을 통해 확인해야 하는 값이다. 또한 단계마다 R²가 낮아 예측 수율을 정확한 목표치로 삼기보다 범위로 해석해야 한다는 점이 정해지지 않은 상태로 남아 있다.

## 7. 모델의 성능과 한계

표 6. 모델 검증 결과

| 모델 | 항목 | 값 |
|---|---|---|
| Yield-BERT | 대조 A: 실측 / 예측 / 절대 오차(%p) | 0.00 / 4.31 / 4.31 |
| Yield-BERT | 대조 B: 실측 / 예측 / 절대 오차(%p) | 30.84 / 29.62 / 1.22 |
| Yield-BERT | 대조 C: 실측 / 예측 / 절대 오차(%p) | 99.62 / 93.11 / 6.51 |
| Yield-BERT | 순위가 뒤바뀐 쌍 | 없음 |
| DRFP + 랜덤 포레스트 | 시험 반응 수 | 225 |
| DRFP + 랜덤 포레스트 | MAE(%p) | 20.81 |
| DRFP + 랜덤 포레스트 | R² | 0.2310 |
| DRFP + 랜덤 포레스트 | 평균 예측 기준 MAE(%p) | 26.36 |
| Yield-BERT USPTO gram | R² (배포된 평가 기록) | 0.1166 |
| Yield-BERT USPTO gram | 무작위 대조 R² | -0.0004 |
| Yield-BERT USPTO milligram | R² (배포된 평가 기록) | 0.1945 |
| Yield-BERT USPTO milligram | 무작위 대조 R² | 0.0002 |

![그림 3. Yield-BERT의 학습 범위 안 대조군](figures/fig3_yieldbert.png){width=14}

Buchwald-Hartwig 체크포인트는 학습 범위 안에서 대조 A, B, C의 절대 오차가 각각 4.31%p, 1.22%p, 6.51%p로 나타났고 순위가 뒤바뀐 쌍은 없었다. 그러나 이 체크포인트는 Buchwald-Hartwig coupling 반응 부류에 묶여 있어 이 경로에는 적용할 수 없었다.

USPTO 체크포인트는 반응 부류에 묶이지 않아 이 경로에 쓸 수 있었지만 R²는 낮았다. gram 규모는 배포된 평가 기록 R²가 0.1166이고 무작위 대조 R²가 -0.0004였으며, 예측 폭은 12.5%p, 무작위 대조 폭은 0.27%p였다. milligram 규모는 배포된 평가 기록 R²가 0.1945이고 무작위 대조 R²가 0.0002였으며, 예측 폭은 36.85%p, 무작위 대조 폭은 0.08%p였다. 신호는 있으나 정밀하지 않으며, 이 R²는 배포된 평가 기록이고 우리가 재현한 값이 아니다.

DRFP 회귀는 시험 반응 225개에서 MAE 20.81%p, R² 0.2310을 보였고 평균 예측 기준 MAE 26.36%p보다 나았다.

실행 과정에서는 여러 도구가 막혔다. AiZynthFinder는 채택한 네 단계 모두 템플릿 라벨이 '0.0 Unrecognized'로 나와 반응 유형을 제공하지 못했다. ASKCOS는 기본 포트 9901이 이 컴퓨터의 Windows 예약 포트 구간에 속해 바인딩할 수 없었고 8901로 바꿔 실행했다. Parrot은 inference.py에서 pandarallel이 Windows spawn에서 작업자 프로세스에 함수를 전달하지 못해 NameError가 났고, models/utils.py에서는 pandas 2.x에서 제거된 DataFrame.append를 pd.concat으로 바꿔야 했다. SynthEx는 첫 실행에서 전략 생성 직후 'checkpoint digest mismatch: strategies.json'으로 중단됐으나, 체크포인트의 digest가 LF 줄바꿈 문자열로 계산되는 반면 Windows의 텍스트 모드 쓰기가 LF를 CRLF로 바꿔 저장해 생긴 문제였고, artifacts.py의 읽기·쓰기 네 곳에 인코딩과 줄바꿈을 명시해 해결했다. Buchwald-Hartwig 체크포인트와 DRFP 회귀는 네 단계 전부에서 적용 범위 밖으로 판정됐고, 같은 저장소의 USPTO 체크포인트만 반응 부류에 묶이지 않아 이 경로에 적용할 수 있었으며 보고한 수율은 거기서 나왔다.

## 8. 사용한 모델과 설정

표 7. 사용한 모델

| 역할 | 모델 | 버전 또는 커밋 | 설정 | 실행 여부 |
|---|---|---|---|---|
| 합성 경로 | AiZynthFinder | 4.4.1 | pip install aizynthfinder==4.4.1 (conda env: aizynth, python 3.10), 확장 정책 uspto(uspto_model.onnx + uspto_templates.csv.gz), 필터 정책 uspto(uspto_filter_model.onnx), 재고 zinc(zinc_stock.hdf5) | 실행함 |
| 합성 경로 | SynthEx | e4ff392ef0e9bdd58799922444901d6e76e5e6fd+dirty | profile manuscript, config skill/references/synthex.manuscript.local.yml, LLM 제공 gemini, LLM 모델 gemini-3.1-pro-preview, LLM 제공 BAZE API Gateway(https://factchat-cloud.mindlogic.ai/v1/gateway/gemini), completion_stage_enabled false, run_id 4f1c0834528516d9 | 실행함 |
| 합성 조건 | ASKCOS | d3422bf7681d6dd62abec214ac2ddbb319d6031f | model v2 FP, endpoint POST /api/v2/condition/FP, 요청 필드 smiles/reagents/n_conditions, uvicorn app.main:app --host 127.0.0.1 --port 8901, 온도 단위 켈빈, 점수 의미 반응물별 점수의 곱이며 수율이 아님 | 실행함 |
| 합성 조건 | Parrot | 0fb2325567e21011589641544e32427c8244e2a9 | checkpoint outputs/Parrot_train_in_USPTO_Condition_enhance, config configs/config_inference_use_uspto.yaml, predicts_temperature false, 점수 의미 빔 서치 로그 확률 순위 점수이며 수율이 아님 | 실행함 |
| 수율 | Yield-BERT | d9e6b87ce1b881978490d68bfc00021e3b48127a | checkpoint trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10, 훈련 반응 부류 Buchwald-Hartwig coupling, applicable_to_route_steps false | 실행함 |
| 수율 | DRFP | f3b713446a3c869d56d1f40ae4884e5ade796c83 (0.3.7) | regressor random forest(n_estimators=1000, random_state=42), 훈련 데이터 data/az/az-2048-3-true.pkl.gz 공식 분할 0번, applicable_to_route_steps false | 실행함 |
| 수율 | Yield-BERT (USPTO) | d9e6b87ce1b881978490d68bfc00021e3b48127a | checkpoints trained_models/uspto/uspto_gram_random_test_epochs_2_pretrained/checkpoint-19762-epoch-2, trained_models/uspto/uspto_milligram_random_test_epochs_2_pretrained/checkpoint-30204-epoch-2, 훈련 반응 부류 USPTO(반응 부류에 묶이지 않음), applicable_to_route_steps true | 실행함 |

AiZynthFinder는 conda 환경 aizynth에서 python 3.10으로 4.4.1을 설치했다. 확장 정책과 필터 정책은 uspto 모델을 썼고, 재고는 zinc_stock.hdf5를 사용했다. SynthEx는 커밋 e4ff392ef0e9bdd58799922444901d6e76e5e6fd+dirty를 사용했고, LLM 호출은 gemini-3.1-pro-preview를 BAZE API Gateway로 우회시켰다. API 키는 환경변수에만 두었고 설정 파일과 산출물에는 기록하지 않았다. SynthEx의 completion_stage_enabled는 false로 두어 AiZynthFinder 보완 단계를 껐고, 경로 탐색은 AiZynthFinder를 따로 돌려 확보했다. SynthEx는 LLM 기반 전략 수립이 어떤 경로를 내는지 비교하는 용도로만 썼다. artifacts.py의 write_text/read_text에는 encoding='utf-8'과 newline='\n'을 지정했고, 이는 Windows 텍스트 모드 쓰기가 LF를 CRLF로 바꿔 checkpoint digest 대조가 실패하는 문제를 해결하기 위한 것이다. 수정 전 원본은 artifacts.py.orig로 보존했다.

ASKCOS context recommender는 공식 Docker 이미지 대신 conda 환경으로 python 3.8.17, rdkit 2020.09.5, tensorflow-cpu 2.7.4를 직접 재현해 uvicorn으로 띄웠다. 기본 포트 9901은 이 컴퓨터에서 Windows 예약 구간(9812-9911)에 속해 바인딩할 수 없어 8901을 사용했다. Parrot은 inference.py에서 pandarallel 대신 apply를, models/utils.py에서 DataFrame.append 대신 pd.concat을 쓰도록 수정했고, 이는 Windows spawn에서 작업자 프로세스에 함수를 전달하지 못하는 문제와 pandas 2.x에서 제거된 API 문제 때문이다. 수정 전 원본은 같은 위치에 *.orig로 보존했고, 예측 로직은 바꾸지 않았다. Yield-BERT의 Buchwald-Hartwig 체크포인트와 DRFP는 applicable_to_route_steps가 false이므로 이 경로의 단계별 수율에 적용할 수 없다. Yield-BERT USPTO는 gram과 milligram 체크포인트 모두 applicable_to_route_steps가 true이므로 단계별 수율에 적용할 수 있다. gram 체크포인트의 보고된 R²는 0.11658362440393955, milligram 체크포인트는 0.19451833224696147이며, 무작위 대조군 R²는 gram -0.0004296655970628116, milligram 0.0002041348917025676이다.

추가 분석에 쓴 도구는 9절부터 11절에서 따로 적는다.

## 9. 추가 분석 1 — 양자화학 계산으로 본 단계별 열역학

MOPAC 23.2.6으로 PM7 방법을 써서 관련 화학종 20종의 기체 상태 생성 엔탈피를 계산했다. 이 가운데 실험 생성 엔탈피가 있는 14종과 비교하여 계산값의 신뢰도를 확인했다. 모든 계산은 기체 상태를 기준으로 수행되었다.

표 8. PM7 생성 엔탈피와 실험값 비교

| 물질 | 분자식 | PM7 생성 엔탈피(kcal/mol) | 실험 생성 엔탈피(kcal/mol) | 오차(kcal/mol) | 실험값 출처 |
|---|---|---|---|---|---|
| 수소 기체 | H2 | -32.01 | 0.00 | -32.01 | 정의 |
| 이산화탄소 | CO2 | -84.52 | -94.05 | +9.54 | Cox, Wagman, et al., 1984 |
| 메테인 | CH4 | -14.40 | -17.89 | +3.49 | Chase, 1998 |
| 플루오린화수소 | HF | -61.94 | -65.32 | +3.38 | Cox, Wagman, et al., 1984 |
| 아세톤 | C3H6O | -55.47 | -52.22 | -3.25 | Wiberg, Crocker, et al., 1991 |
| 벤젠 | C6H6 | 22.96 | 19.81 | +3.14 | Roux, Temprado, et al., 2008 |
| 아이소뷰테인 | C4H10 | -28.95 | -32.08 | +3.13 | Pittam and Pilcher, 1972 |
| 에틸 아세테이트 | C4H8O2 | -104.42 | -106.46 | +2.04 | Wiberg, Crocker, et al., 1991 |
| 프로페인 | C3H8 | -23.09 | -25.02 | +1.94 | Pittam and Pilcher, 1972 |
| 에테인 | C2H6 | -18.20 | -20.08 | +1.88 | Manion, 2002 |
| 아세트산 | C2H4O2 | -102.20 | -103.49 | +1.29 | Weltner W., 1955 |
| 톨루엔 | C7H8 | 13.20 | 11.97 | +1.22 | Roux, Temprado, et al., 2008 |
| 에탄올 | C2H6O | -55.87 | -55.93 | +0.06 | Rossini, 1932 |
| 물 | H2O | -57.80 | -57.80 | 0.00 | Cox, Wagman, et al., 1984 |

계산값의 평균 절대 오차는 4.74 kcal/mol이다. 수소 분자에서 오차가 -32.01 kcal/mol로 유독 크며, 수소 분자를 뺀 평균 절대 오차는 2.642 kcal/mol로 줄어든다.

오차가 큰 작은 분자는 실험값으로 바꾸어 반응 엔탈피를 다시 계산했다. 이렇게 한 이유는 PM7 계산값이 실험값과 크게 어긋나는 화학종이 반응 엔탈피에 과도하게 영향을 주는 것을 막기 위해서이다.

![그림 5. 단계별 반응 엔탈피](figures/fig5_enthalpy.png){width=15}

표 9. 단계별 반응 엔탈피

| 단계 | 반응 유형 | 반응 엔탈피 PM7만(kcal/mol) | 반응 엔탈피 보정(kcal/mol) | 발열·흡열 | 실험값으로 바꾼 화학종 |
|---|---|---|---|---|---|
| 1 | 말로네이트 음이온의 방향족 치환(아릴화) | -8.05 | -11.44 | 발열 | 플루오린화수소 |
| 2 | 말로네이트 다이에스터의 선택적 단일 가수분해 | 5.64 | 5.58 | 흡열 | 물; 에탄올 |
| 3 | 아릴 케톤의 메틸렌으로의 환원(탈산소) | 32.41 | -31.61 | 발열 | 수소 기체; 물 |
| 4 | 탈카르복실화 및 잔여 에스터 제거 | 1.24 | -8.36 | 발열 | 물; 이산화탄소; 에탄올 |

보정값을 기준으로 보면 1단계, 3단계, 4단계는 발열이고 2단계는 흡열이다. 3단계와 4단계는 보정 전에는 각각 32.41 kcal/mol, 1.24 kcal/mol로 흡열이었으나 보정 후 -31.61 kcal/mol, -8.36 kcal/mol로 발열로 바뀌어 부호가 반전되었다. 보정하지 않은 값을 그대로 썼다면 3단계와 4단계를 흡열로 판단했을 것이다. 이 계산은 기체 상태 기준이므로 용매 효과가 빠져 있고, 자유 에너지가 아니라 엔탈피만 본 것이므로 반응이 실제로 진행되는지는 이 값만으로 말할 수 없다.

## 10. 추가 분석 2 — 3차원 구조로 본 반응 자리의 접근성

앞 절에서 최적화한 같은 구조를 써서 반응 자리의 입체 접근성을 쟀다. 묻힌 부피 비율은 반응 자리에 반지름 3.5 Å 공을 씌워 그 안이 얼마나 차 있는지 센 값이며, 값이 클수록 시약이 닿기 어렵다.

![그림 4. 반응 자리의 3차원 공간 채움 구조](figures/fig4_cpk.png){width=15}

표 10. 반응 자리의 입체 지표

| 단계 | 역할 | 물질 | 묻힌 부피 비율(%) | 용매 접근 넓이(Å²) | 4 Å 안 무거운 원자 |
|---|---|---|---|---|---|
| 1 | 친전자체 | 4'-플루오로이소뷰티로페논 | 39.88 | 5.90 | 6 |
| 1 | 친핵체 | 다이에틸 메틸말로네이트 | 51.45 | 1.00 | 9 |
| 2 | 친전자체 | 다이에틸 2-메틸-2-[4-(2-메틸프로판오일)페닐]말로네이트 | 60.78 | 5.16 | 12 |
| 3 | 친전자체 | 3-에톡시-2-메틸-2-[4-(2-메틸프로판오일)페닐]-3-옥소프로판산 | 55.01 | 5.51 | 9 |
| 4 | 친전자체 | 3-에톡시-2-메틸-2-[4-(2-메틸프로필)페닐]-3-옥소프로판산 | 59.79 | 5.38 | 12 |

![그림 6. 반응 자리의 묻힌 부피 비율](figures/fig6_buried.png){width=15}

공격을 받는 자리끼리 비교하면 2단계가 가장 붐비고 1단계가 가장 트여 있다. 2단계 친전자체의 묻힌 부피 비율은 60.78%로 가장 높고, 1단계 친전자체는 39.88%로 가장 낮다.

1단계에서 공격하는 자리는 말로네이트의 산성 탄소이며, 이 자리의 용매 접근 넓이는 1.00 Å²로 유독 작다. 이 자리가 공격한 뒤에는 사차 탄소가 된다.

이 값은 바닥 상태 반응물 한 형태만 본 값이고 전이 상태나 촉매 표면, 용매는 넣지 않았으므로 반응 속도를 예측하지 않는다.

## 11. 추가 분석 3 — 끓는점과 녹는점으로 본 반응 중 상태

값의 출처는 EPI Suite 4.11 판이다. 내려받은 프로그램이 화면 전용이므로 미국 환경보호청이 같은 판을 제공하는 REST 서비스를 썼다. 온도는 ASKCOS가 단계마다 1순위로 권한 값이다. Parrot은 온도를 예측하지 않으므로 Parrot이 1순위로 권한 용매도 ASKCOS 온도에서 봤다.

표 11. 단계 온도에서의 물질 상태

| 단계 | 단계 온도(°C) | 물질 | 제안한 모델 | 녹는점(°C) | 끓는점(°C) | 그 온도에서의 상태 |
|---|---|---|---|---|---|---|
| 1 | 19.55 | DMF | Parrot | -31.98 | 117.42 | 액체 |
| 1 | 19.55 | THF | ASKCOS | -84.89 | 69.36 | 액체 |
| 1 | 19.55 | 수소화나트륨 | ASKCOS + Parrot | 추정값 없음 | 추정값 없음 | 판정하지 않음 |
| 1 | 19.55 | 4'-플루오로이소뷰티로페논 | 경로 | 7.22 | 212.96 | 액체 |
| 1 | 19.55 | 다이에틸 2-메틸-2-[4-(2-메틸프로판오일)페닐]말로네이트 | 경로 | 62.73 | 365.39 | 고체 |
| 1 | 19.55 | 다이에틸 메틸말로네이트 | 경로 | -82.69 | 174.44 | 액체 |
| 2 | 39.04 | 물 | ASKCOS | 추정값 없음 | 추정값 없음 | 판정하지 않음 |
| 2 | 39.04 | 수산화칼륨 | ASKCOS + Parrot | 추정값 없음 | 추정값 없음 | 판정하지 않음 |
| 2 | 39.04 | 에탄올 | ASKCOS + Parrot | -87.84 | 65.11 | 액체 |
| 2 | 39.04 | 3-에톡시-2-메틸-2-[4-(2-메틸프로판오일)페닐]-3-옥소프로판산 | 경로 | 152.83 | 403.61 | 고체 |
| 2 | 39.04 | 다이에틸 2-메틸-2-[4-(2-메틸프로판오일)페닐]말로네이트 | 경로 | 62.73 | 365.39 | 고체 |
| 3 | 42.60 | 수소 기체 | ASKCOS | 추정값 없음 | 추정값 없음 | 판정하지 않음 |
| 3 | 42.60 | 에탄올 | ASKCOS + Parrot | -87.84 | 65.11 | 액체 |
| 3 | 42.60 | 팔라듐 | ASKCOS + Parrot | 추정값 없음 | 추정값 없음 | 판정하지 않음 |
| 3 | 42.60 | 3-에톡시-2-메틸-2-[4-(2-메틸프로판오일)페닐]-3-옥소프로판산 | 경로 | 152.83 | 403.61 | 고체 |
| 3 | 42.60 | 3-에톡시-2-메틸-2-[4-(2-메틸프로필)페닐]-3-옥소프로판산 | 경로 | 138.13 | 380.95 | 고체 |
| 4 | 86.36 | 수산화나트륨 | ASKCOS + Parrot | 추정값 없음 | 추정값 없음 | 판정하지 않음 |
| 4 | 86.36 | 에탄올 | Parrot | -87.84 | 65.11 | 기체 |
| 4 | 86.36 | 3-에톡시-2-메틸-2-[4-(2-메틸프로필)페닐]-3-옥소프로판산 | 경로 | 138.13 | 380.95 | 고체 |
| 4 | 86.36 | 이부프로펜 | 경로 | 94.22 | 323.11 | 고체 |

가장 중요한 발견은 4단계에서 Parrot이 1순위로 권한 용매인 에탄올의 추정 끓는점 65.11 °C가 ASKCOS가 1순위로 권한 온도 86.36 °C보다 낮다는 점이다. 두 모델의 1순위를 그대로 합치면 용매가 끓는다는 뜻이고, 그 조합을 쓰려면 환류 장치를 달거나 온도를 끓는점 아래로 낮춰야 한다. 이것은 한 모델만 보아서는 드러나지 않는 문제다.

녹는점이 반응 온도보다 높은 경로 물질이 여럿이다. 다만 반응은 용매에 녹여 하므로 그것만으로 막히지는 않고 용해도를 확인해야 한다는 뜻이다.

한계는 모든 값이 추정값이라는 점이다. 녹는점 추정 오차는 끓는점보다 크다. 추정값이 나오지 않은 물질로는 물, 수산화나트륨, 수산화칼륨, 수소 기체, 수소화나트륨, 팔라듐이 있다. 이 물질들에 대해서는 상태를 판정하지 않았다.

## 12. 추가 분석 4 — 같은 Skill을 다른 하네스에서 돌린 결과

같은 SKILL.md와 같은 근거 자료를 주고 하네스만 바꾸어 같은 보고서가 나오는지 비교했다. 두 하네스는 Claude Code와 OpenCode이며, 두 하네스 모두 Solar Pro 4를 썼다. 다른 것은 하네스뿐이다. 절 구성과 수치와 결론이 같으면 재현된 것으로 본다. 두 번 돌렸고, 아래 표와 문단은 2차 실행 기준이며, 비교에 넣은 두 판은 `harness/`에 그대로 남겨 두었다.

표 12. 두 하네스가 만든 보고서 비교

| 항목 | Claude Code | OpenCode | 비교 |
|---|---|---|---|
| 절 제목 | 14개 | 14개 | 같음 |
| 표 줄 수 | 131 | 131 | 같음 |
| 넣은 그림 | 6개 | 6개 | 같음 |
| 표 캡션 | 12개 | 11개 | 다름 |
| 본문에 나온 수치 | 226개 | 223개 | 96.9% 일치 |
| 한쪽에만 나온 수치 | 5개 | 2개 | 모순 없음 |

2차 실행에서 절 제목, 넣은 그림, 표의 줄 수는 모두 같았다. 본문에 나온 수치의 일치율은 96.9%였다. 한쪽에만 나온 수치는 서로 어긋나는 값이 아니라 어느 보조 수치를 문장에 넣었는지가 달랐을 뿐이며, 그 수치는 Claude Code 쪽에 72.84, 73.11, 98.7, 131, 8901이, OpenCode 쪽에 95.2, 118이 있었다. 이 가운데 98.7과 131은 Claude Code 12절이 직전 비교 결과를 인용한 것이고, 95.2와 118은 OpenCode 12절이 근거 폴더에 있던 1차 비교 값을 인용한 것이어서, 양쪽 12절이 각자 자기 자신을 세고 있었다. 실제로 다른 보조 수치는 72.84, 73.11, 8901 세 개뿐이며, 앞의 둘은 gram 무작위 대조의 범위이고 마지막은 ASKCOS를 띄운 포트다. OpenCode는 그 보조 수치를 문장에 넣지 않았을 뿐 어긋나는 값을 쓴 것이 아니다.

두 번 모두 쪽수를 세는 대목에서 갈렸다. 1차에서는 OpenCode가 DOCX를 PDF 읽는 도구로 열어 39쪽이라는 값을 얻고 20쪽 제한을 넘었다고 판단했으며, 실제 쪽수는 두 보고서 모두 18쪽이었다. 그래서 Skill 문서에 쪽수는 Word로 센다고 적었다. 2차에서는 같은 하네스가 그 Word 호출을 PowerShell 한 줄로 직접 짜다 따옴표에서 거듭 막혔고, 결국 쪽수를 확인하지 못한 채 끝냈다. 세는 방법만 적었을 뿐 실행할 명령을 적어 두지 않은 것이 원인이었다. 이후 쪽수를 세고 PDF로 내보내는 일을 `skill/scripts/page_count.ps1` 한 줄 호출로 바꾸어 Skill 문서에 적었다. 이 비교의 쓸모는 두 결과가 같았다는 확인보다, 문서가 비워 둔 자리를 두 번 다 같은 곳에서 찾아낸 데 있었다.

## 13. 참고문헌

이 목록에는 모델의 논문, 계산 방법의 출처, 사용한 소프트웨어와 데이터베이스, 코드 저장소가 포함된다. 서지정보는 사람이 하나씩 찾아 확인한 것만 적었고, 확인하지 못한 것은 지어내지 않고 저장소 주소와 커밋으로만 적었다. 각 항목 끝에는 그 문헌을 이 보고서의 어느 대목에 썼는지 적어 두었다. 표 8의 실험값 출처 이름들은 NIST Chemistry WebBook이 각 값에 붙여 둔 1차 출처이며 목록 끝에 모아 두었다.

**모델과 계산 방법**

- [1] Genheden, S.; Thakkar, A.; Chadimová, V.; Reymond, J.-L.; Engkvist, O.; Bjerrum, E. AiZynthFinder: a fast, robust and flexible open-source software for retrosynthetic planning. J. Cheminform. 2020, 12, 70. DOI: 10.1186/s13321-020-00472-1 — 합성 경로 탐색 (2절)
- [2] Saigiridharan, L.; Hassen, A. K.; Lai, H.; Torren-Peraire, P.; Engkvist, O.; Genheden, S. AiZynthFinder 4.0: developments based on learnings from 3 years of industrial application. J. Cheminform. 2024, 16, 57. DOI: 10.1186/s13321-024-00860-x — 쓴 판은 4.4.1
- [3] Gao, H.; Struble, T. J.; Coley, C. W.; Wang, Y.; Green, W. H.; Jensen, K. F. Using Machine Learning To Predict Suitable Conditions for Organic Reactions. ACS Cent. Sci. 2018, 4 (11), 1465-1476. DOI: 10.1021/acscentsci.8b00357 — ASKCOS 조건 추천 (4절)
- [4] Wang, X.; Hsieh, C.-Y.; Yin, X.; Wang, J.; Li, Y.; Deng, Y.; Jiang, D.; Wu, Z.; Du, H.; Chen, H.; Li, Y.; Liu, H.; Wang, Y.; Luo, P.; Hou, T.; Yao, X. Generic Interpretable Reaction Condition Predictions with Open Reaction Condition Datasets and Unsupervised Learning of Reaction Center. Research 2023, 6, 0231. DOI: 10.34133/research.0231 — Parrot 조건 예측 (4절)
- [5] Schwaller, P.; Vaucher, A. C.; Laino, T.; Reymond, J.-L. Prediction of chemical reaction yields using deep learning. Mach. Learn.: Sci. Technol. 2021, 2, 015016. DOI: 10.1088/2632-2153/abc81d — Yield-BERT (5절). 적용 불가로 판정
- [6] Probst, D.; Schwaller, P.; Reymond, J.-L. Reaction classification and yield prediction using the differential reaction fingerprint DRFP. Digital Discovery 2022, 1 (2), 91-97. DOI: 10.1039/D1DD00006C — DRFP (5절). 적용 불가로 판정
- [7] Stewart, J. J. P. Optimization of parameters for semiempirical methods VI: more modifications to the NDDO approximations and re-optimization of parameters. J. Mol. Model. 2013, 19 (1), 1-32. DOI: 10.1007/s00894-012-1667-x — PM7 반경험적 양자화학 (9절)
- [8] Wang, S.; Witek, J.; Landrum, G. A.; Riniker, S. Improving Conformer Generation for Small Rings and Macrocycles Based on Distance Geometry and Experimental Torsional-Angle Preferences. J. Chem. Inf. Model. 2020, 60 (4), 2044-2058. DOI: 10.1021/acs.jcim.0c00025 — ETKDGv3 초기 구조 (9·10절)
- [9] Falivene, L.; Cao, Z.; Petta, A.; Serra, L.; Poater, A.; Oliva, R.; Scarano, V.; Cavallo, L. Towards the online computer-aided design of catalytic pockets. Nat. Chem. 2019, 11, 872-879. DOI: 10.1038/s41557-019-0319-5 — %Vbur 정의와 계산 관행 (10절)
- [10] Bondi, A. van der Waals Volumes and Radii. J. Phys. Chem. 1964, 68 (3), 441-451. DOI: 10.1021/j100785a001 — %Vbur 의 반데르발스 반지름 (10절)

**소프트웨어와 데이터베이스**

- [11] MOPAC, 23.2.6판. conda-forge 로 설치했다. https://openmopac.github.io — PM7 계산 (9절)
- [12] RDKit: Open-source cheminformatics, 2026.09.2판. https://www.rdkit.org — 구조 처리·그림·SASA 전반
- [13] NIST Chemistry WebBook, NIST Standard Reference Database Number 69. National Institute of Standards and Technology, Gaithersburg MD. https://webbook.nist.gov/chemistry/ — PM7 을 검증한 실험 생성 엔탈피 14종 (9절, 표 8)
- [14] U.S. EPA. Estimation Programs Interface (EPI) Suite, 4.11판. https://www.epa.gov/tsca-screening-tools/epi-suitetm-estimation-program-interface — 끓는점·녹는점 추정 (11절)
- [15] U.S. EPA. Chemical Transformation Simulator (CTS), EPI Suite 4.11 을 제공하는 REST 서비스. https://qed.epa.gov/cts/ — 11절 물성 질의. 내려받은 EPI Suite 가 화면 전용이라 이쪽을 썼다
- [16] Upstage. Solar Pro 4 (solar-pro-4-260806, 2026-08-06). 요청 모델명 solar-pro4, BAZE API Gateway 경유. — 보고서 본문 전체 작성

**코드 저장소**

- [17] AiZynthFinder 4.4.1 https://github.com/MolecularAI/aizynthfinder
- [18] SynthEx (submission 분기, 커밋 e4ff392) https://github.com/schwallergroup/synthex — 3절 경로 비교. 논문 서지정보는 확인하지 못해 저장소로만 적는다
- [19] ASKCOS v2 context_recommender (커밋 d3422bf) https://gitlab.com/mlpds_mit/askcosv2/context_recommender
- [20] Parrot (커밋 0fb2325) https://github.com/wangxr0526/Parrot
- [21] rxn_yields / Yield-BERT (커밋 d9e6b87) https://github.com/rxn4chemistry/rxn_yields
- [22] DRFP 0.3.7 (커밋 f3b7134) https://github.com/reymond-group/drfp

**표 8 의 실험값 1차 출처**

표 8 의 '실험값 출처' 열에 적은 이름들이다. NIST Chemistry WebBook 이 각 값에 붙여 둔 1차 출처이며, 물질별 WebBook 주소는 skill/references/nist_heats_of_formation.json 에 있다. '정의'는 홑원소 물질의 생성 엔탈피가 정의상 0 이라는 뜻이다.

Chase, 1998, Cox, Wagman, et al., 1984, Manion, 2002, Pittam and Pilcher, 1972, Rossini, 1932, Roux, Temprado, et al., 2008, Weltner W., 1955, Wiberg, Crocker, et al., 1991.
