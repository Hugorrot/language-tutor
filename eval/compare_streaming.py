"""Compare time to first tutor audio for the same text turn, three runs per endpoint.

Start the backend with a real API key, then run from the repository root:
    python eval/compare_streaming.py
This makes real chat and TTS calls; do not use FAKE_LLM=1 for report numbers.
"""
import argparse
import statistics
import time

import httpx


def one_run(client: httpx.Client, endpoint: str, index: int) -> tuple[float, float]:
    learner = client.post("/api/learner", json={"name": f"Latency test {index}", "target_language": "Italian"})
    learner.raise_for_status()
    start = client.post("/api/session/start", json={"learner_id": learner.json()["learner_id"],
                                                     "scenario": "telling a friend about your weekend"})
    start.raise_for_status()
    session_id = start.json()["session_id"]
    sent = time.perf_counter()
    if endpoint.endswith("/stream"):
        first = None
        with client.stream("POST", endpoint, data={"session_id": str(session_id),
                                                     "text": "Ieri sono andato al cinema con un amico."}) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                import json
                event = json.loads(line)
                if event["type"] == "audio" and event.get("audio_b64") and first is None:
                    first = time.perf_counter()
        finished = time.perf_counter()
    else:
        response = client.post(endpoint, data={"session_id": str(session_id),
                                               "text": "Ieri sono andato al cinema con un amico."})
        response.raise_for_status()
        finished = time.perf_counter()
        first = finished if response.json().get("audio_b64") else None
    if first is None:
        raise RuntimeError("No audio returned. Run with an OpenAI key, not offline or TEXT_ONLY mode.")
    return (first - sent) * 1000, (finished - sent) * 1000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    with httpx.Client(base_url=args.url, timeout=120) as client:
        for endpoint in ("/api/session/turn", "/api/session/turn/stream"):
            results = [one_run(client, endpoint, i) for i in range(args.runs)]
            first, total = zip(*results)
            print(f"{endpoint}: first_audio_mean={statistics.mean(first):.0f} ms, "
                  f"first_audio_p90={sorted(first)[int(.9 * (len(first)-1))]:.0f} ms, "
                  f"total_mean={statistics.mean(total):.0f} ms, n={len(results)}")


if __name__ == "__main__":
    main()
