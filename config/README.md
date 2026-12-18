# 설정 폴더

로컬 실행 환경에서만 필요한 모델·자산 경로와 실행 한도를 관리한다.

`project.template.yaml`을 복사해 `project.local.yaml`을 만든다. 로컬 파일에는 API 키를 직접
쓰지 말고 **환경변수 이름만** 적는다. `project.local.yaml`은 `.gitignore`에 있다.

이 프로젝트에서 쓰는 환경변수는 `BAZE_API_KEY` 하나다. Solar Pro 4와 SynthEx의 LLM 호출이
이 값을 읽는다. 저장소의 어떤 파일에도 키 값 자체는 기록하지 않는다.
