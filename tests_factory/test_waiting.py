from datetime import datetime, timezone

import pytest

from factory import state, waiting

START = datetime(2027, 1, 5, 3, 0, tzinfo=timezone.utc).timestamp()


def bucket(left, minutes=None, name="gemini-5h"):
    return {"id": name, "remaining": left, "reset": minutes and datetime.fromtimestamp(START + minutes * 60, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


class Clock:
    """Đồng hồ giả và agent giả: mỗi lần hỏi hạn mức trả về câu trả lời tiếp theo, hết thì lặp câu cuối."""

    def __init__(self, *replies):
        self.time, self.replies, self.asked = START, list(replies), 0

    def quota(self):
        self.asked += 1
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]

    def sleep(self, seconds):
        assert seconds > 0
        self.time += seconds


@pytest.fixture
def run(tmp_path):
    run = state.Run.create(tmp_path, "mock", "x")
    run.set("paused", "Hết hạn mức")
    return run


def wait(run, clock):
    return waiting.wait(run, clock, now=lambda: clock.time, sleep=clock.sleep)


def minutes(clock):
    return (clock.time - START) / 60


def test_doi_toi_gio_hoi(run):
    clock = Clock([bucket(0, 90), bucket(0.8, 9000, "gemini-weekly")], [bucket(1, 390)])
    assert wait(run, clock) and minutes(clock) == 91 and run.data["waiting_until"] is None


def test_luu_gio_dang_doi_de_trang_web_hien(run):
    clock, seen = Clock([bucket(0, 90)], [bucket(1)]), []
    sleep = clock.sleep
    clock.sleep = lambda s: (seen.append(state.Run.load(run.folder.parent, run.id).data), sleep(s))
    wait(run, clock)
    assert datetime.fromisoformat(seen[0]["waiting_until"]).timestamp() == START + 91 * 60 and seen[0]["status"] == "paused"


@pytest.mark.parametrize("quota", [
    [bucket(0, 9000, "gemini-weekly")], [bucket(0, 90), bucket(0, 9000, "gemini-weekly")]])
def test_het_han_muc_tuan_thi_khong_doi(run, quota):
    clock = Clock(quota)
    assert not wait(run, clock) and minutes(clock) == 0 and "không đợi" in run.data["reason"] and "ngày" in run.data["reason"]


@pytest.mark.parametrize("quota", [None, [], [bucket(0)], [bucket(0.5, 90)], [{"id": "gemini-5h", "remaining": 0, "reset": "x"}]])
def test_khong_biet_gio_hoi_thi_thu_lai_sau_15_phut(run, quota):
    clock = Clock(quota, [bucket(1)])
    assert wait(run, clock) and minutes(clock) == 15


def test_han_muc_cua_model_khac_khong_tinh():
    assert waiting.empty([bucket(0, 90, "3p-weekly"), bucket(0.01)]) == [bucket(0.01)]


def test_qua_gio_ma_van_het_thi_hoi_lai_thua_va_co_gioi_han(run):
    """Giờ hồi đã qua nhưng số còn lại chưa đổi: mỗi phút hỏi một lần, và không đợi mãi."""
    clock = Clock([bucket(0, 1)])
    assert not wait(run, clock)
    assert 359 <= minutes(clock) <= 361 and clock.asked <= 362
