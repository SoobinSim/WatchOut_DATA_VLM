# WatchOut_DATA_VLM

무인 매장 CCTV 영상에서 이상행동을 분석하기 위해 실제로 작성·실행한 데이터 전처리, Video VLM 추론, 출력 검증 및 평가 자료를 정리한 저장소입니다.

이 브랜치는 외장 SSD에 보관되어 있던 작업물을 기준으로 구성했습니다. 코드는 임의로 새로 만든 예제가 아니라 기존 작업 파일을 파트별로 배치했고, 생성 CSV·JSON·JSONL·프롬프트도 실행 기록과 함께 보존했습니다.

## 전체 흐름

```text
AI-Hub MP4/XML (비공개 로컬)
        ↓
영상 선별·중복 제거
        ↓
프레임 전처리 및 16-frame 입력 생성
        ↓
Qwen3-VL 추론 (B0~B6, B2/B3 프레임 선택 실험)
        ↓
JSON/JSONL 구조 검증
        ↓
수동 검수·영상별 평가·오류 분석 CSV
```

## 파트별 문서

| 파트 | 문서 | 내용 |
|---|---|---|
| 데이터 전처리 | [`data/data_preprocessing/README.md`](data/data_preprocessing/README.md) | 선별, XML 이벤트 후보, 프레임, VLM 입력 생성 |
| VLM 추론 | [`VLM/README.md`](VLM/README.md) | Qwen3-VL/MLX-VLM 실행 코드와 B0~B6 실험 |
| 프롬프트 | [`VLM/prompts/README.md`](VLM/prompts/README.md) | Prompt A/B/C 및 B4/B5/B6 변형 |
| 평가 | [`evaluation/README.md`](evaluation/README.md) | 추론 JSONL을 CSV 지표와 오류 분석으로 변환 |
| 검증 | [`validation/README.md`](validation/README.md) | 데이터·입력·출력 구조 검증과 보존된 리포트 |
| 생성 산출물 | [`data/README.md`](data/README.md) | 공개 가능한 CSV/JSON/JSONL 산출물 정책 |

## 확인된 작업 범위

- 기존 400개 기준: 이상행동 300개와 정상행동 100개를 결합한 입력·검증 산출물
- 전처리 결과: 영상별 16프레임 입력, XML 기반 이벤트 후보 CSV, 검토 목록 CSV
- 추론 실험: B0/B1 전체 영상 입력, B2/B3 후보 구간·프레임 선택 입력, B4/B5/B6 변형 실험
- 결과: Mac Studio에서 생성한 JSONL, 영상별 평가 CSV, 비교·실패 사례·수동 검토 CSV
- 추가 선별: 750개 분할 매니페스트와 dev/test 및 B4/B5 실험 산출물

최종 1,000개 구축 계획과 실제 보존된 300/400/750개 산출물은 구분합니다. 계획을 실제 완료 결과처럼 표시하지 않았습니다.

## 저장소 구조

```text
.
├── data/                         # 생성 CSV/JSON/JSONL와 전처리 코드
│   └── data_preprocessing/       # 기존 전처리 코드와 통합 worker pipeline
├── VLM/                          # 추론 코드, 프롬프트, 입력·결과 실험 기록
├── evaluation/                   # 평가 코드와 실제 결과 파일
├── validation/                   # 검증 코드와 보존된 검증 리포트
├── VLM/prompts/                  # 실제 사용 프롬프트와 실험별 변형
└── README.md
```

## 라벨 표기 주의

원본 데이터 분류와 실험 시점에 따라 유기 행동이 `dumping` 또는 `abandonment`로 표기되어 있습니다. `data/data_preprocessing`의 일부 worker prompt는 `dumping`을 사용하고, 기존 VLM prompt와 평가 CSV는 `abandonment`를 사용하는 기록이 있습니다. 두 표기를 하나의 정답 체계로 임의 변환하지 않고, 각 실험 산출물의 원래 표기를 보존했습니다.

## 공개 범위

다음은 저장소에 포함하지 않습니다.

- AI-Hub 원본 MP4/XML/JPG와 프레임 폴더
- 모델 가중치, 개인 계정 정보, API key 및 토큰
- 외장 SSD의 절대 경로

CSV·JSON·JSONL의 외장 SSD 경로는 `dataset/...` 또는 `<local-volume>` 형태로 정리했습니다. 영상 ID, 라벨, 프레임 시간, 모델 출력 및 평가 결과처럼 파이프라인을 이해하는 데 필요한 생성 메타데이터는 보존했습니다.

## 실행 전제

모든 스크립트는 실제 데이터가 있는 로컬 환경에서 실행해야 합니다. 프레임 이미지와 모델을 저장소에서 제공하지 않으므로, 실행 전에 입력 JSON/CSV의 경로를 로컬 데이터 루트에 맞춰 연결해야 합니다. Python 전처리에는 OpenCV가 필요하고, Apple Silicon VLM 추론에는 사용한 MLX-VLM 환경이 필요합니다.

## 현재 상태

이 브랜치는 기존 PR의 루트 정리 위에 외장 SSD의 실제 코드·프롬프트·생성 산출물·파트별 문서를 추가한 작업 브랜치입니다. 기본 브랜치에 병합하지 않았으며, 원격 반영 후에도 PR 검토를 거치는 것을 전제로 합니다.
