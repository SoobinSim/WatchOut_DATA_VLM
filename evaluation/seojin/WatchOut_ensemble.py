"""WatchOut 저장 예측 결합 · Python 3.9+ · 패키지 설치나 모델 실행 없이 사용.

실행 예시 (파일이 있는 폴더에서, 한 줄로 실행)
python3 WatchOut_ensemble.py --final final.jsonl --b0 B0_A_inference.jsonl --b1 B1_B_inference.jsonl --observe observe.jsonl --gt test150_GT_reviewed.csv --count 150

--final 은 공통 실행기의 final.jsonl, final_per_video_blind.csv 또는 결과 ZIP.
--b0/--b1 은 기존 균등 프레임 + A/B 프롬프트 결과. --observe 는 1차 관찰 뒤
사건을 판정한 observe 결과. 보조 파일이 부분적으로만 있으면 영상 ID로 연결한다.
없는 보조 파일의 옵션은 생략 가능. 그 경우 적용 범위가 달라지므로 coverage를 함께 보고한다.
GT는 예측 후 채점에만 사용. --gt 를 생략하면 예측표와 점주 확인 목록을 만든다.
owner_queue.csv는 동일 장소·날짜·시작 초의 영상을 하나로 묶는다. 원본 예측자가
같은 유형을 서로 다른 카메라에서 보고했으면 먼저 표시한다. 보류는 따로 표시한다.
"""
import argparse
import csv
import io
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile, ZipFile


TYPES = ("theft", "damage", "smoking", "abandonment")
# Same model, prompts and inference code.
# Difference: transformers 5.23.0 vs 5.24.0.
PROTOCOL = "25ed4d84ee198ca6466690d4b08b88e5ca1748bdb5fd261656afd7cf9370b799"

ALLOWED_PROTOCOLS = {
    "25ed4d84ee198ca6466690d4b08b88e5ca1748bdb5fd261656afd7cf9370b799",
    "3b7bfe7501df4efc7da8ebf983234673469d46390cdb9575a581ec38553bbb4f",
}
CAMERA = re.compile(r"_([A-Z]{3})_(\d{2}-\d{2})_(\d{2})-(\d{2})-(\d{2})_(C[A-Z])_RGB_")
STAGES = ("single_camera", "camera_plus_legacy", "plus_own_observe", "ensemble")


@contextmanager
def primary_stream(path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            members = [n for n in archive.namelist() if n.split("/")[-1] == "final.jsonl"
                       and "__MACOSX" not in n.split("/")]
            if len(members) != 1:
                raise ValueError("ZIP 안에 공통 실행기의 final.jsonl 파일이 정확히 1개 필요합니다.")
            with archive.open(members[0]) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig") as text:
                yield text, False
    else:
        with path.open(encoding="utf-8-sig", newline="") as text:
            yield text, path.suffix.lower() == ".csv"


def json_lines(stream):
    for number, line in enumerate(stream, 1):
        if line.strip():
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSONL {number}번째 줄을 확인하세요.") from exc


def normalize(label):
    return "abandonment" if label == "dumping" else label


def concrete(events):
    if not isinstance(events, list):
        raise ValueError("유효한 events 배열이 필요합니다.")
    labels = {normalize(event["event_type"]) for event in events}
    unknown = labels.difference(TYPES, {"unclear"})
    if unknown:
        raise ValueError(f"사건 유형 확인 필요: {unknown}")
    return frozenset(labels.intersection(TYPES))


def add_prediction(dest, vid, value):
    if not vid or not isinstance(vid, str):
        raise ValueError("video_id가 비었습니다.")
    if vid in dest and dest[vid] != value:
        raise ValueError(f"같은 영상의 유효한 예측이 서로 다릅니다: {vid}")
    dest[vid] = value


def load_primary(path, count):
    pred = {}
    abstained = {}
    protocols = set()
    with primary_stream(path) as (stream, is_csv):
        rows = csv.DictReader(stream) if is_csv else json_lines(stream)
        for row in rows:
            protocols.add(row.get("protocol_sha256"))
            if row.get("protocol_sha256") not in ALLOWED_PROTOCOLS:
                raise ValueError("공통 B5→B4 실행기의 최종 결과와 프로토콜 SHA가 다릅니다.")
            if is_csv:
                if row["decision"] not in {"alert", "no_event", "unclear"}:
                    raise ValueError(f"완료되지 않은 최종 CSV 행: {row['video_id']}")
                labels = concrete(json.loads(row["predicted_events_json"]))
                hold = row["decision"] == "unclear"
                if (row["decision"] == "alert") != bool(labels):
                    raise ValueError(f"최종 CSV 경보와 사건 목록 불일치: {row['video_id']}")
            else:
                if row.get("prompt_id") != "final" or row.get("status") != "completed":
                    raise ValueError("완료된 final.jsonl을 지정하세요. B4/B5 개별 파일은 분기 전 결과입니다.")
                labels = concrete(row["parsed_output"]["events"])
                hold = bool(row["abstained"])
            add_prediction(pred, row["video_id"], labels)
            add_prediction(abstained, row["video_id"], hold)
    if count <= 0 or len(pred) != count:
        raise ValueError(f"최종 고유 영상 {len(pred)}개, 지정한 --count {count}개. 담당 테스트셋을 확인하세요.")
    return pred, abstained, sorted(protocols)


def auxiliary(path, role, ids):
    pred = {}
    if path is None:
        return pred
    relevant = set()
    with path.open(encoding="utf-8-sig") as stream:
        for row in json_lines(stream):
            vid = row["video_id"]
            if vid not in ids:
                continue
            relevant.add(vid)
            if role == "observe":
                if row.get("method") != "observe":
                    raise ValueError("observe 방식의 저장 결과를 지정하세요.")
            else:
                experiment = row.get("experiment") or row.get("experiment_id")
                prompt = {"B0": "A", "B1": "B"}[role]
                if experiment != role or row.get("prompt_id") != prompt or row.get("segment_id") is not None:
                    raise ValueError(f"기존 {role}·프롬프트 {prompt} 전체 영상 결과가 필요합니다 ({vid}).")
            if row.get("status") not in {"success", "completed"}:
                continue
            parsed = row.get("parsed_output")
            if parsed is None and role != "observe":
                segments = row.get("segment_results") or []
                if len(segments) == 1 and segments[0].get("segment_id") is None:
                    parsed = segments[0].get("parsed_output")
            if not isinstance(parsed, dict):
                raise ValueError(f"{role} {vid}: 전체 영상의 parsed_output을 찾지 못했습니다.")
            add_prediction(pred, vid, concrete(parsed["events"]))
    if not pred:
        raise ValueError(f"{role} 파일에 이 테스트셋과 일치하는 유효 예측이 없습니다 (ID 일치 {len(relevant)}개). 파일을 확인하거나 옵션을 생략하세요.")
    return pred


def camera_key(vid):
    match = CAMERA.search(vid)
    if not match:
        raise ValueError(f"장소·날짜·시각·카메라를 읽을 수 없는 video_id: {vid}")
    site, day, hour, minute, second, cam = match.groups()
    return site, day, int(hour) * 3600 + int(minute) * 60 + int(second), cam


def peers(vid, cameras):
    site, day, when, cam = cameras[vid]
    groups = defaultdict(list)
    for other, (s, d, t, c) in cameras.items():
        if site == s and day == d and abs(when - t) <= 3:
            groups[c].append(other)
    exact_only = len(groups[cam]) > 1
    available = []
    for c, candidates in groups.items():
        keep = [v for v in candidates if cameras[v][2] == when] if exact_only or len(candidates) > 1 else candidates
        if len(keep) > 1:
            raise ValueError(f"같은 카메라 {c}·같은 시각에 복수 영상: {vid}")
        available.extend(keep)
    return sorted(available)


def combine(base, b0, b1, obs, cameras):
    stages = {stage: {} for stage in STAGES}
    details = {}
    for vid, own in base.items():
        nearby = peers(vid, cameras)
        corroborated = set()
        for event in TYPES:
            b1_votes = [v for v in nearby if event in b1.get(v, ())]
            if len(b1_votes) >= 2 or any(event in b0.get(v, ()) for v in b1_votes):
                corroborated.add(event)
        camera = corroborated.union(*(base[v] for v in nearby))
        direct = camera.union(obs.get(vid, ()))
        # One hop only. Use original observations; never feed a merged prediction back in.
        sources = {v: sorted(obs[v] - direct) for v in nearby if v != vid and v in obs and obs[v] - direct}
        final = direct.union(*(sources.values()))
        for stage, value in zip(STAGES, (own, camera, direct, final)):
            stages[stage][vid] = value
        # Record the raw camera/video that actually reported each accepted type.
        evidence = defaultdict(set)
        for v in nearby:
            for event in base[v] | obs.get(v, frozenset()):
                evidence[event].add(v)
            for event in corroborated.intersection(b1.get(v, ())):
                evidence[event].add(v)
        if set(evidence) != final:
            raise ValueError(f"경보와 근거 영상 목록 불일치: {vid}")
        details[vid] = (nearby, sources, evidence)
    return stages, details


def make_queue(cameras, final, abstained, details):
    # Exactly equal site, day and start second. Near-time camera matching is
    # only for evidence, and is not a transitive rule for merging notifications.
    groups = defaultdict(list)
    for vid, key in cameras.items():
        groups[key[:3]].append(vid)
    queue = []
    for (site, day, sec), members in sorted(groups.items()):
        alerted = sorted(v for v in members if final[v])
        held = sorted(v for v in members if abstained[v] and not final[v])
        if not alerted and not held:
            continue
        source = defaultdict(set)
        for v in alerted:
            for event, videos in details[v][2].items():
                source[event].update(videos)
        cross = sorted(e for e, ids in source.items() if len({cameras[v][3] for v in ids}) >= 2)
        clock = f"{sec//3600:02}:{sec//60%60:02}:{sec%60:02}"
        queue.append({
            "목록": "경보" if alerted else "판단 보류",
            "표시 순서": 1 if cross else (2 if alerted else 3),
            "장소": site, "날짜": day, "촬영 시작시각": clock,
            "예측한 유형": "|".join(sorted(source)), "두 카메라 이상에서 나온 유형": "|".join(cross),
            "경보가 뜬 영상 수": len(alerted), "경보 영상 ID": "|".join(alerted),
            "사람이 확인할 보류 영상 ID": "|".join(held),
            "같은 시각의 전체 영상 ID": "|".join(sorted(members)),
            "유형별 근거 영상 ID": json.dumps({e:sorted(ids) for e,ids in sorted(source.items())},ensure_ascii=False),
        })
    return sorted(queue,key=lambda r:(r["표시 순서"],r["장소"],r["날짜"],r["촬영 시작시각"])), groups


def load_gt(path, column, ids):
    truth = {}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        if not {"video_id", column} <= set(rows.fieldnames or []):
            raise ValueError(f"GT에 video_id와 {column} 열이 필요합니다. 다른 정답 열이면 --gt-column 으로 지정하세요.")
        for row in rows:
            vid = row["video_id"]
            if vid not in ids:
                continue
            if vid in seen:
                raise ValueError(f"GT 중복 ID: {vid}")
            seen.add(vid)
            label = normalize(row[column].strip().lower())
            if "review_status" in row and row["review_status"].strip().lower() not in {"reviewed", "verified"}:
                continue
            if label in {"", "uncertain", "unclear"}:
                continue
            if label not in (*TYPES, "normal"):
                raise ValueError(f"GT 유형 확인 필요: {vid}, {label}")
            truth[vid] = label
    if seen != set(ids) or not truth:
        raise ValueError(f"GT ID 일치 {len(seen)}/{len(ids)}, 채점 가능한 확정 라벨 {len(truth)}개.")
    return truth


def ratio(n, d):
    return n / d if d else None


def measures(tp, fp, fn):
    return dict(tp=tp, fp=fp, fn=fn, precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn), f1=ratio(2*tp, 2*tp+fp+fn))


def score(pred, truth):
    counts = Counter((label != "normal", bool(pred[v])) for v, label in truth.items())
    tp, fp, fn, tn = [counts[a, p] for a, p in [(True,True),(False,True),(True,False),(False,False)]]
    per = {}
    for e in TYPES:
        hit = sum(t == e and e in pred[v] for v,t in truth.items())
        extra = sum(t != e and e in pred[v] for v,t in truth.items())
        miss = sum(t == e and e not in pred[v] for v,t in truth.items())
        per[e] = {**measures(hit, extra, miss), "gt_videos": hit+miss,
                  "any_alert": sum(t == e and bool(pred[v]) for v,t in truth.items())}
    totals = [sum(m[k] for m in per.values()) for k in ("tp","fp","fn")]
    exact = sum(pred[v] == ({t} if t != "normal" else set()) for v,t in truth.items())
    return dict(scored=len(truth), exact=exact, binary={**measures(tp,fp,fn),"tn":tn,"normal_false_alert_rate":ratio(fp,fp+tn)},
                type_micro=measures(*totals), type_macro_f1=sum(m["f1"] or 0 for m in per.values())/len(TYPES), per_type=per)


def score_groups(groups, final, truth):
    counts = Counter()
    partial = mixed = 0
    for vids in groups.values():
        if any(v not in truth for v in vids):
            partial += 1
            continue
        labels = {truth[v] for v in vids}
        abnormal = bool(labels - {"normal"})
        mixed += int(len(labels) > 1)
        flagged = any(final[v] for v in vids)
        counts[abnormal,flagged] += 1
    return dict(abnormal_groups=counts[True,False]+counts[True,True], detected_groups=counts[True,True],
                normal_groups=counts[False,False]+counts[False,True], false_alert_groups=counts[False,True],
                mixed_class_groups=mixed, incomplete_gt_groups=partial)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--final", type=Path, required=True, help="final.jsonl, final_per_video_blind.csv 또는 공통 결과 ZIP")
    for flag in ("b0","b1","observe","gt"):
        parser.add_argument("--"+flag, type=Path)
    parser.add_argument("--gt-column", default="reviewed_class")
    parser.add_argument("--count", type=int, default=150)
    parser.add_argument("--out", type=Path, default=Path.cwd(), help="결과 폴더를 새로 만들 상위 폴더")
    args = parser.parse_args()
    base, abstained, protocols = load_primary(args.final, args.count)
    b0, b1, obs = [auxiliary(path, role, base) for path, role in [(args.b0,"B0"),(args.b1,"B1"),(args.observe,"observe")]]
    cameras = {v:camera_key(v) for v in base}
    stages, details = combine(base, b0, b1, obs, cameras)
    final = stages["ensemble"]
    queue, groups = make_queue(cameras, final, abstained, details)
    alert_groups = sum(r["목록"]=="경보" for r in queue)
    coverage = dict(final=len(base), B0=len(b0), B1=len(b1), observe=len(obs), primary_abstained=sum(abstained.values()))
    report = dict(protocol_sha256=protocols[0] if len(protocols) == 1 else None, protocol_sha256_list=protocols, camera_window_seconds=3, coverage=coverage,
                  supplied={k:getattr(args,k) is not None for k in ("b0","b1","observe")},
                  owner_queue=dict(groups=len(groups), alerted_videos=sum(map(bool,final.values())),
                                   alert_groups=alert_groups, hold_only_groups=len(queue)-alert_groups))
    print(f"적용 범위 · 최종 {len(base)}개 / B0 {len(b0)}개 / B1 {len(b1)}개 / observe {len(obs)}개")
    if args.gt:
        truth = load_gt(args.gt, args.gt_column, base)
        report["gt_excluded"] = len(base)-len(truth)
        report["metrics"] = {s:score(p, truth) for s,p in stages.items()}
        report["owner_queue"]["evaluation"] = score_groups(groups,final,truth)
        for s,m in report["metrics"].items():
            b = m["binary"]
            print(f"{s} · 이상 영상 경보 {b['tp']}/{b['tp']+b['fn']} · 정상 오탐 {b['fp']}/{b['fp']+b['tn']}"
                  f" · 유형 적중 {m['type_micro']['tp']}/{b['tp']+b['fn']} · 엄격 일치 {m['exact']}/{m['scored']}")
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("WatchOut_ensemble_%Y%m%d_%H%M%S_"), dir=args.out))
    with (folder/"per_video.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["video_id",*STAGES,"review_alert","primary_abstained","has_B0","has_B1","has_observe","context_video_ids","added_observe_source_ids_and_types"])
        for vid in base:
            nearby, sources, _ = details[vid]
            writer.writerow([vid,*("|".join(sorted(stages[s][vid])) for s in STAGES),int(bool(stages["ensemble"][vid])),
                             int(abstained[vid]),int(vid in b0),int(vid in b1),int(vid in obs),
                             "|".join(nearby),json.dumps(sources,ensure_ascii=False)])
    with (folder/"owner_queue.csv").open("w",encoding="utf-8-sig",newline="") as f:
        columns = ["목록","표시 순서","장소","날짜","촬영 시작시각","예측한 유형",
                   "두 카메라 이상에서 나온 유형","경보가 뜬 영상 수","경보 영상 ID",
                   "사람이 확인할 보류 영상 ID","같은 시각의 전체 영상 ID","유형별 근거 영상 ID"]
        writer = csv.DictWriter(f,fieldnames=columns)
        writer.writeheader()
        writer.writerows(queue)
    (folder/"summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    if args.gt:
        with (folder/f"test{args.count}_metrics.csv").open("w",encoding="utf-8-sig",newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["method","videos","exact","alarm_tp","alarm_fp","alarm_fn","alarm_f1","type_micro_f1","type_macro_f1"])
            for s,m in report["metrics"].items():
                b = m["binary"]
                writer.writerow([s,m["scored"],m["exact"],b["tp"],b["fp"],b["fn"],b["f1"],m["type_micro"]["f1"],m["type_macro_f1"]])
    print(f"점주 확인 목록 · 영상 경보 {report['owner_queue']['alerted_videos']}개 → 시간대별 카드 {alert_groups}건, 보류만 있는 시간대 {len(queue)-alert_groups}건")
    print(f"owner_queue.csv · per_video.csv · summary.json 저장 완료 · {folder}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        sys.exit(f"입력 확인 필요 · {exc}")
