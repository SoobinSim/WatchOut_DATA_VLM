"""담당분(서진 100 + 수빈 150 등) 결과를 합쳐 WatchOut_ensemble.py로 한 번에 채점한다.

담당분 사이에도 같은 장면의 다른 카메라 영상이 있어, 각자 점수를 더하지 않고
입력을 합친 뒤 다시 실행해야 다중 카메라 결합이 같은 규칙으로 적용된다.

실행 예시 (저장소 루트에서, 한 줄로)
python evaluation/team250.py --final evaluation/seojin/inputs/final.jsonl soobin_final.jsonl --observe evaluation/seojin/inputs/observe.jsonl --b0 B0_A_inference.jsonl --b1 B1_B_inference.jsonl --gt evaluation/seojin/inputs/test100_GT.csv GT_test150_soobin_final_with_status.csv --out evaluation/team250/results_new

--final 과 --gt 는 여러 파일을 받는다. --b0/--b1/--observe 는 있는 파일만 넣는다.
GT 정답 열은 reviewed_class 또는 gt_event_type, 검수 상태는 reviewed 또는 verified를 확정으로 본다.
"""
import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ENSEMBLE = Path(__file__).resolve().parent / "seojin" / "WatchOut_ensemble.py"
LABEL_COLUMNS = ("gt_event_type", "reviewed_class")
CONFIRMED = {"reviewed", "verified"}


def merge_jsonl(paths, dest):
    seen = set()
    with dest.open("w", encoding="utf-8") as out:
        for path in paths:
            with path.open(encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    key = (row.get("video_id"), row.get("prompt_id"), row.get("segment_id"), row.get("method"))
                    if key in seen:
                        continue  # 같은 파일을 두 번 넣은 경우 등 완전 중복만 제거
                    seen.add(key)
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")


def merge_gt(paths, dest):
    rows = {}
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            column = next((c for c in LABEL_COLUMNS if c in (reader.fieldnames or [])), None)
            if column is None:
                raise ValueError(f"{path}: 정답 열({', '.join(LABEL_COLUMNS)})이 없습니다.")
            for row in reader:
                vid = row["video_id"]
                if vid in rows:
                    raise ValueError(f"GT 중복 ID: {vid}")
                status = (row.get("review_status") or "reviewed").strip().lower()
                rows[vid] = (row[column].strip(), "verified" if status in CONFIRMED else status)
    with dest.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["video_id", "gt_event_type", "review_status"])
        for vid, (label, status) in rows.items():
            writer.writerow([vid, label, status])


def count_final(path):
    with path.open(encoding="utf-8") as f:
        return len({json.loads(line)["video_id"] for line in f if line.strip()})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--final", type=Path, nargs="+", required=True)
    parser.add_argument("--gt", type=Path, nargs="+", required=True)
    for flag in ("b0", "b1", "observe"):
        parser.add_argument("--" + flag, type=Path, nargs="+")
    parser.add_argument("--out", type=Path, default=Path("results_new"))
    args = parser.parse_args()

    work = Path(tempfile.mkdtemp(prefix="watchout_team_inputs_"))
    merge_jsonl(args.final, work / "final.jsonl")
    merge_gt(args.gt, work / "gt.csv")
    command = [sys.executable, str(ENSEMBLE), "--final", str(work / "final.jsonl"),
               "--gt", str(work / "gt.csv"), "--gt-column", "gt_event_type",
               "--count", str(count_final(work / "final.jsonl")), "--out", str(args.out)]
    for flag in ("b0", "b1", "observe"):
        paths = getattr(args, flag)
        if paths:
            merge_jsonl(paths, work / f"{flag}.jsonl")
            command += ["--" + flag, str(work / f"{flag}.jsonl")]
    print("합친 입력:", work)
    sys.exit(subprocess.call(command))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"입력 확인 필요 · {exc}")
