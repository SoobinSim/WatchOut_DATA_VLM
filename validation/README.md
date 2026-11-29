# 검증

전처리 입력, 데이터셋 구성, VLM 출력 JSON의 구조적 무결성을 확인한 코드와 보존 리포트를 정리합니다.

## 코드

| 위치 | 파일 | 역할 |
|---|---|---|
| `validation/` | `check_source_data.py` | 원본 MP4/XML 구성·매칭 확인 |
| `validation/` | `validate_dataset_300.py` | 이상행동 300개 입력 검증 |
| `validation/` | `validate_combined_400.py` | 이상행동·정상행동 400개 통합 검증 |
| `validation/` | `validate_vlm_output.py` | VLM 출력 필드·시간·근거 검증 |
| `VLM/` | `validate_vlm_output.py` | VLM 실행 계열의 출력 검증 |
| `VLM/scripts/macstudio/` | `validate_vlm_output.py` | Mac Studio 배치 결과 검증 계열 |
| `data/data_preprocessing/worker_pipeline/` | `validate_vlm_output.py` | worker pipeline 결과 검증 |

동일한 이름의 검증기가 여러 위치에 있는 것은 실험 시점별 입력 스키마가 달랐기 때문입니다. 재현할 때는 실행 코드와 같은 계열의 검증기를 사용합니다.

## 보존된 리포트

- [`artifacts/300/`](artifacts/300/): 300개 전처리 리포트
- [`artifacts/400/`](artifacts/400/): 400개 통합 데이터셋 리포트
- [`artifacts/inference_ready/`](artifacts/inference_ready/): inference-ready 300개 리포트
- [`artifacts/inference_ready_400/`](artifacts/inference_ready_400/): 400개 입력 요약·검증 리포트

검증 리포트는 외장 SSD에 생성되어 있던 결과를 그대로 보존하되, 파일 안의 외장 SSD 절대경로는 공개용 복사본에서 상대화했습니다.

## 검증 범위

1. 데이터 수량과 유형 구성
2. MP4/XML stem 대응
3. 프레임 수·시간 순서·중복 Frame ID
4. 입력 경로 존재성 및 상대경로 규칙
5. 출력 JSON 필수 필드와 허용 이벤트 유형
6. 사건 시작·종료 시간과 근거 Frame ID

이 검증은 파일 형식과 무결성을 확인하는 단계입니다. 프레임의 시각적 근거가 실제 사건을 증명하는지는 [`../evaluation/README.md`](../evaluation/README.md)의 수동 검토·평가 단계에서 판단합니다.

## 실행 전제

원본 영상·XML·프레임은 저장소에 없으므로 로컬 데이터가 있어야 일부 검증을 다시 실행할 수 있습니다. 공개용 매니페스트의 `dataset/...` 경로는 로컬 데이터 루트에 맞춰 연결해야 합니다.
