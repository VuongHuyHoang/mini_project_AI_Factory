"""Đợi hạn mức Antigravity hồi lại. Chỉ hỏi CLI số còn lại và giờ hồi, không gọi model."""
import time
from datetime import datetime

MAX_WAITS = 3            # số lần đợi cho một lần bấm chạy
MAX_SECONDS = 6 * 3600   # lâu hơn thế là hạn mức tuần, người dùng tự chạy tiếp sau
EMPTY = 0.02             # còn ít hơn mức này thì coi là hết
UNKNOWN = 15 * 60        # không biết giờ hồi thì thử lại sau từng này giây
AFTER = 60               # thêm một chút sau giờ hồi


def empty(quota):
    """Các hạn mức của model Gemini đã hết. Hạn mức của model khác không ảnh hưởng tới factory."""
    return [q for q in quota or [] if q["id"].startswith("gemini") and q["remaining"] <= EMPTY]


def ready_at(quota, now):
    """Thời điểm nên chạy tiếp."""
    try:
        return max(now, *(datetime.fromisoformat(q["reset"]).timestamp() for q in empty(quota) or [{}])) + AFTER
    except (ValueError, TypeError, KeyError):  # không có hạn mức nào hết, hoặc không đọc được giờ hồi
        return now + UNKNOWN


def clock(moment, now):
    at = datetime.fromtimestamp(moment)
    return f"{at:%H:%M}" if at.date() == datetime.fromtimestamp(now).date() else f"{at:%H:%M ngày %d/%m}"


def wait(run, agent, now=time.time, sleep=time.sleep):
    """True khi nên chạy tiếp, False nếu phải đợi quá lâu. Bị tắt giữa chừng thì lần chạy vẫn ở trạng thái tạm dừng."""
    started, quota = now(), agent.quota()
    while True:
        target = ready_at(quota, now())
        if target - started > MAX_SECONDS:
            run.data["waiting_until"] = None
            run.set("paused", f"Hết hạn mức, tới {clock(target, now())} mới hồi nên không đợi. Chạy tiếp sau giờ đó")
            return False
        run.data["waiting_until"] = datetime.fromtimestamp(target).astimezone().isoformat(timespec="seconds")
        run.save()
        print(f"Hết hạn mức, đợi tới {clock(target, now())} rồi tự chạy tiếp...", flush=True)
        while now() < target:  # xem giờ thật, vì máy có thể ngủ trong lúc đợi
            sleep(min(30, max(1, target - now())))
        quota = agent.quota()
        if not empty(quota):
            run.data["waiting_until"] = None
            run.save()
            return True
