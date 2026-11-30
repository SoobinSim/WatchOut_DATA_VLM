# 테스트 영상 100개 다중 카메라 평가

개발에서 선택한 B5→B4 예측과 다른 카메라의 저장된 예측을 같은 영상 ID에서 비교했다. 동일 장소·날짜에서 시작 시각이 가까운 카메라를 연결한다. 실제 사용한 입력의 범위는 영상별 CSV의 has_B0, has_B1, has_observe에 기록했다.

## 실행

Python 3.9 이상에서 검수 정답과 모델 출력 파일을 준비한 뒤 실행한다. 추가 패키지는 필요 없다.

```sh
python WatchOut_ensemble.py --final final.jsonl --b0 B0_A_inference.jsonl --b1 B1_B_inference.jsonl --observe observe.jsonl --gt test100_GT_reviewed.csv --count 100 --out results_new
```

`--out` 아래에 실행 시각이 붙은 폴더가 생기고, 그 안에 `per_video.csv`, `owner_queue.csv`, `summary.json`이 저장된다. `--gt`를 주면 `test{count}_metrics.csv`도 함께 저장된다. 없는 보조 파일(`--b0`, `--b1`, `--observe`)은 생략할 수 있으며, 생략하면 후속 단계 점수가 달라진다.

## 결과

검수 영상 100개 중 이상 72개, 정상 28개였다. 단일 카메라의 이상 경보는 19/72, 사건 유형 micro-F1은 28.6%였다. 같은 영상에서 저장 예측을 결합한 후속 분석에서는 경보 39/72, 경보 F1 70.3%, 유형 micro-F1 50.9%, macro-F1 46.4%, 정상 오탐 0/28이었다. 이 결과는 같은 테스트를 재사용한 사후 비교다.

- per_video.csv — 영상별 단계별 예측 및 근거 카메라
- owner_queue.csv — 경보 영상 39개를 같은 시간대로 묶은 점주 검토 목록 16건
- test100_metrics.csv — 단계별 채점 결과. F1은 0~1 범위

## 다른 담당분 추가 (예: 수빈 150개)

같은 스크립트를 `--count 150`으로 실행하고, 결과를 `evaluation/<이름>/results/`에 같은 파일명으로 둔다. 원본 입력(`final.jsonl`, `observe.jsonl`, 정답 CSV)은 `evaluation/<이름>/inputs/`에 둔다.

```sh
python evaluation/seojin/WatchOut_ensemble.py --final final.jsonl --gt GT_test150_soobin_final_with_status.csv --gt-column gt_event_type --count 150 --out results_new
```

B0·B1·observe 결과가 있으면 `--b0`, `--b1`, `--observe`로 함께 넣는다. 검수 상태가 `reviewed` 또는 `verified`인 정답만 채점하고, `uncertain`은 제외한다.

## 팀 250개 통합

서진 100개와 수빈 150개 사이에도 같은 장면의 다른 카메라 영상이 있다(14쌍). 담당분 점수를 더하지 말고, 입력을 합쳐 `evaluation/team250.py`로 한 번에 다시 채점한다. 저장소 루트에서 실행한다.

```sh
python evaluation/team250.py --final evaluation/seojin/inputs/final.jsonl evaluation/soobin/inputs/final.jsonl --observe evaluation/seojin/inputs/observe.jsonl --gt evaluation/seojin/inputs/test100_GT.csv evaluation/soobin/inputs/GT_test150_soobin_final_with_status.csv --out evaluation/team250/results_new
```

수빈 쪽 observe·B0·B1 결과가 있으면 각 옵션 뒤에 파일을 이어서 넣는다. 결과 폴더의 `per_video.csv`, `owner_queue.csv`, `test250_metrics.csv`(불확실 제외 시 실제 채점 수는 summary.json의 gt_excluded 참고)를 `evaluation/team250/results/`에 올린다.

`inputs/`의 서진 파일만으로 실행하면 구버전 B0·B1 결합 단계가 빠져 서진 100개의 후속 경보가 39/72가 아니라 35/72로 나온다. 같은 조건으로 비교하려면 테스트 영상의 구버전 B0(`B0_A_inference.jsonl`)·B1(`B1_B_inference.jsonl`) 결과를 `--b0`, `--b1`로 함께 넣고, 넣지 못했으면 결과에 그 사실을 적는다.
