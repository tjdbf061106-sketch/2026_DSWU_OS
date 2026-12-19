"""generate_report.py 의 호출 설정과 안전장치를 API 없이 검사한다.

Solar Pro 4 를 실제로 부르지 않는다. `call_model` 과 `model_limits` 를 가짜로
바꿔 끼우고 `main()` 을 돌리므로, API 키나 잔액 없이도 돌아간다. 검사하는 것은
모델의 답이 아니라 우리가 모델에게 보내는 설정과, 설정이 어긋났을 때 실행이
멈추는지다.

    python skill/scripts/test_generation_settings.py

여덟 가지를 본다.
  1. 기본값에서는 reasoning 필드를 아예 보내지 않는다 (제출본과 같은 조건).
  2. --reasoning-effort 를 주면 그 값이 그대로 전달되고 기록된다.
  3. 값을 보냈는데 서버가 무시하면 (reasoning_tokens=0) 경고하고 거짓으로 기록한다.
  4. 어느 절이든 max_tokens 에 걸려 잘리면 실행을 멈춘다.
  5. 프롬프트가 문맥 한계에 가까워지면 경고한다.
  6. 문서에 없는 값은 한 번도 부르기 전에 거절한다.
  7. 추론을 켜면 max_tokens 를 알아서 올리고, 사람이 낮은 값을 직접 주면 거절한다.
  8. 답이 비어 돌아오면 (추론이 예산을 다 쓴 경우) 멈춘다.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "skill" / "scripts"))
# 가짜 호출만 쓰므로 키는 읽히기만 하고 쓰이지 않는다.
os.environ.setdefault("BAZE_API_KEY", "not-used-by-the-stub")

import generate_report as G  # noqa: E402

REAL_CALL_MODEL = G.call_model          # run() 이 G.call_model 을 가짜로 덮어쓰므로 먼저 잡아 둔다

LIMITS = {"context_limit": 512000, "max_output_tokens": 131072,
          "lifecycle": "current", "deprecated_at": None}
G.model_limits = lambda *a, **k: LIMITS


def stub(finish_reason="stop", reasoning_tokens=0, prompt_tokens=3000):
    def call(endpoint, api_key, model, system, user, temperature, max_tokens,
             timeout, reasoning_effort=None):
        call.seen.append(reasoning_effort)
        usage = {
            "completion_tokens": 100,
            "prompt_tokens": prompt_tokens,
            "total_tokens": prompt_tokens + 100,
            "completion_tokens_details": {"reasoning_tokens": reasoning_tokens},
        }
        return "본문.", usage, finish_reason
    call.seen = []
    return call


def run(extra_argv, call):
    """main() 을 한 번 돌리고 (로그, 멈춘 이유) 를 돌려준다."""
    G.call_model = call
    out = tempfile.mkdtemp()
    sys.argv = ["generate_report.py", "--dir", "results/ibuprofen", "--out", out] + extra_argv
    stderr, sys.stderr = sys.stderr, open(os.devnull, "w", encoding="utf-8")
    try:
        G.main()
    except SystemExit as exc:
        return None, str(exc)
    finally:
        sys.stderr.close()
        sys.stderr = stderr
    return json.loads((Path(out) / "generation_log.json").read_text(encoding="utf-8")), None


def null_content_stops():
    """진짜 call_model 에 content: null 응답을 먹여 본다."""
    import io
    from urllib import request as urlrequest

    body = json.dumps({
        "choices": [{"message": {"content": None}, "finish_reason": "length"}],
        "usage": {"completion_tokens": 4096, "prompt_tokens": 10, "total_tokens": 4106,
                  "completion_tokens_details": {"reasoning_tokens": 4096}},
    }).encode("utf-8")

    class FakeResponse(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    real = urlrequest.urlopen
    urlrequest.urlopen = lambda *a, **k: FakeResponse(body)
    try:
        REAL_CALL_MODEL("https://example.invalid/chat/completions", "k", "solar-pro4",
                        "sys", "user", 0.2, 4096, 10, "max")
    except SystemExit as exc:
        return "no content" in str(exc), str(exc)[:70]
    finally:
        urlrequest.urlopen = real
    return False, "멈추지 않았다"


def check(label, condition, detail):
    print(f"{'OK  ' if condition else 'FAIL'} {label}: {detail}")
    return condition


def main() -> None:
    ok = []

    call = stub()
    log, _ = run([], call)
    ok.append(check("기본값은 reasoning 필드를 보내지 않는다",
                    set(call.seen) == {G.REASONING_OFF} and log["reasoning_honoured"] is None,
                    f"전달값={set(call.seen)} 기록={log['reasoning_effort']} "
                    f"max_tokens={log['max_tokens']} 한계={log['model_limits']['context_limit']}"))

    call = stub(reasoning_tokens=800)
    log, _ = run(["--reasoning-effort", "high", "--max-tokens", "65536"], call)
    ok.append(check("지정한 값이 전달되고 반영 여부가 기록된다",
                    set(call.seen) == {"high"} and log["reasoning_honoured"] is True,
                    f"전달값={set(call.seen)} reasoning_tokens 합계={log['reasoning_tokens_total']}"))

    call = stub(reasoning_tokens=0)
    log, _ = run(["--reasoning-effort", "max", "--max-tokens", "65536"], call)
    ok.append(check("서버가 설정을 무시하면 거짓으로 기록한다",
                    log["reasoning_honoured"] is False,
                    f"reasoning_tokens 합계={log['reasoning_tokens_total']} "
                    f"honoured={log['reasoning_honoured']}"))

    call = stub(finish_reason="length")
    log, err = run([], call)
    ok.append(check("max_tokens 에 걸려 잘리면 멈춘다",
                    log is None and "max_tokens" in (err or ""),
                    (err or "멈추지 않았다").splitlines()[0][:80]))

    call = stub(prompt_tokens=500_000)
    log, _ = run([], call)
    ok.append(check("문맥 한계에 가까우면 기록한다",
                    log["max_prompt_tokens"] == 500_000,
                    f"max_prompt_tokens={log['max_prompt_tokens']} / {LIMITS['context_limit']}"))

    call = stub()
    log, err = run(["--reasoning-effort", "maximum"], call)
    ok.append(check("문서에 없는 값은 부르기 전에 거절한다",
                    log is None and not call.seen and "documented" in (err or ""),
                    f"호출 횟수={len(call.seen)} / {(err or '거절하지 않았다')[:60]}"))

    # max_tokens 를 주지 않았으면 우리 기본값이 낮은 것이므로 올려서 돌린다.
    call = stub(reasoning_tokens=800)
    log, err = run(["--reasoning-effort", "max"], call)
    ok.append(check("추론을 켜면 max_tokens 를 알아서 올린다",
                    log is not None and log["max_tokens"] == G.MIN_MAX_TOKENS_WITH_REASONING,
                    f"기록된 max_tokens={log['max_tokens'] if log else None} / {(err or '')[:60]}"))

    # 사람이 직접 낮은 값을 골랐으면 말없이 바꾸지 않고 멈춘다.
    call = stub()
    log, err = run(["--reasoning-effort", "max", "--max-tokens", "4096"], call)
    ok.append(check("낮은 max_tokens 를 직접 주면 거절한다",
                    log is None and not call.seen and "reasoning tokens are spent" in (err or ""),
                    f"호출 횟수={len(call.seen)} / {(err or '거절하지 않았다')[:60]}"))

    # 서버가 content: null 을 돌려주는 경우. call_model 을 거치지 않고 흉내 내면
    # 의미가 없으므로 진짜 call_model 에 가짜 응답을 먹인다.
    ok.append(check("답이 비어 돌아오면 멈춘다", *null_content_stops()))

    print(f"\n{sum(ok)}/{len(ok)} 통과")
    raise SystemExit(0 if all(ok) else 1)


if __name__ == "__main__":
    main()
