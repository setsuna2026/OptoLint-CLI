"""单题请求与 429/超时退避重试。"""
import json
import random
import time
import urllib.error
import urllib.request

from mm_eval import evaluate


def http_transport(vendor, case, key, timeout=30):
    """OpenAI 兼容 chat/completions；不使用任何默认 key。"""
    req = urllib.request.Request(
        vendor["base_url"].rstrip("/") + "/chat/completions",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        data=json.dumps({
            "model": vendor["model"], "temperature": 0,
            "messages": [{"role": "user", "content": case["prompt"]}],
        }).encode(),
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())["choices"][0]["message"]["content"]


def _is_timeout(exc):
    # urllib 可能将 socket.timeout / TimeoutError 包装进 URLError.reason。
    return isinstance(exc, TimeoutError) or (
        isinstance(exc, urllib.error.URLError)
        and (isinstance(exc.reason, TimeoutError) or str(exc.reason).lower() in ("timed out", "timeout"))
    )


def _request_case(vendor, case, key, transport, timeout, max_retries, backoff_base, backoff_cap):
    start = time.perf_counter()
    window = min(backoff_base, backoff_cap)
    for attempt in range(1, max_retries + 2):
        try:
            cell = evaluate(case, transport(vendor, case, key, timeout))
            cell["status"] = "PASS" if cell["schema_ok"] and not cell["drift"] else "FAIL"
        except Exception as exc:
            is_429 = isinstance(exc, urllib.error.HTTPError) and exc.code == 429
            is_timeout = _is_timeout(exc)
            if (is_429 or is_timeout) and attempt <= max_retries:
                # Equal jitter：指数窗口的后半段随机取值，最终等待始终不超过 cap。
                time.sleep(random.uniform(window / 2, window))
                window = min(backoff_cap, window * 2)
                continue
            # 不记录异常文本（可能含 key、响应正文或请求头）。
            error = (f"HTTP_{exc.code}" if isinstance(exc, urllib.error.HTTPError)
                     else "TimeoutError" if is_timeout else type(exc).__name__)
            cell = {
                "schema_ok": False, "drift": ["<call-failed>"], "error": error,
                "status": "429_SKIP" if is_429 else "FAIL",
            }
        cell["attempts"] = attempt
        cell["seconds"] = round(time.perf_counter() - start, 3)
        return cell
