import pytest

from factory import android

XML = ('<?xml version="1.0"?><hierarchy rotation="0">'
       '<node text="Đăng nhập" resource-id="" class="android.view.View" bounds="[42,174][1038,269]">'
       '<node text="a &amp; b" resource-id="login-email" class="android.widget.EditText" bounds="[42,372][1038,498]" /></node>'
       '<node text="" resource-id="notes-item-7" class="android.view.ViewGroup" bounds="[0,500][100,600]">'
       '<node text="Họp nhóm" resource-id="" class="android.widget.TextView" bounds="[0,500][100,520]" /></node>'
       '<node text="" resource-id="an-sau" class="android.view.View" bounds="[0,0][0,0]" />'
       '</hierarchy>')


class FakePhone(android.Phone):
    """Điện thoại giả: mỗi lần đọc màn hình trả một XML, giữ lại các lệnh đã gửi."""

    def __init__(self, *screens):
        super().__init__("adb", "emulator-5554")
        self.screens, self.sent = list(screens), []

    def shell(self, *args, timeout=30):
        self.sent.append(args)
        if "uiautomator" in args[0]:
            return self.screens.pop(0) if len(self.screens) > 1 else self.screens[0]
        return ""


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(android.time, "sleep", lambda _: None)


def test_doc_man_hinh():
    nodes = android.parse_screen(XML + "UI hierchary dumped to: /dev/tty\n")
    email = android.find(nodes, "login-email")
    assert email.text == "a & b" and email.center == (540, 435)
    assert android.find(nodes, "login") is None
    assert android.find(nodes, "notes-item-*").id == "notes-item-7"
    assert android.find(nodes, "an-sau") is None  # không có kích thước thì không bấm được


@pytest.mark.parametrize("text", ["ERROR: could not get idle state.", "", "<hierarchy><node"])
def test_man_hinh_chua_doc_duoc(text):
    assert android.parse_screen(text) == []


def test_tap_cho_den_khi_phan_tu_hien_ra():
    phone = FakePhone("ERROR: could not get idle state.", XML)
    phone.tap("login-email")
    assert phone.sent[-1] == ("input", "tap", "540", "435")


def test_khong_thay_thi_bao_cac_testid_dang_co():
    phone = FakePhone(XML)
    with pytest.raises(android.PhoneError) as error:
        phone.wait("notes-save", timeout=0)
    assert "notes-save" in str(error.value) and "login-email" in str(error.value)


def test_nhap_chu_thay_noi_dung_cu():
    phone = FakePhone(XML)
    phone.fill("login-email", "Hop to 2")
    assert ("input", "keyevent", "KEYCODE_MOVE_END") in phone.sent
    delete = next(args for args in phone.sent if "KEYCODE_DEL" in args)
    assert delete.count("KEYCODE_DEL") >= len("a & b")
    assert ("input", "text", "Hop%sto%s2") in phone.sent


@pytest.mark.parametrize("text", ["Họp", "a; reboot", "a$(x)", "a'b", "100%s"])
def test_chi_nhap_chu_khong_dau(text):
    with pytest.raises(ValueError):
        FakePhone(XML).fill("login-email", text)


@pytest.mark.parametrize("output,names,expected", [
    ("List of devices attached\nemulator-5554\tdevice\n\n", {"emulator-5554": "factory"}, "emulator-5554"),
    ("List of devices attached\nemulator-5554\toffline\n", {}, None),
    ("List of devices attached\nemulator-5554\tdevice\n", {"emulator-5554": "may-khac"}, None),
    ("List of devices attached\nR58N123\tdevice\nemulator-5556\tdevice\n", {"R58N123": "factory", "emulator-5556": "factory"}, "emulator-5556"),
    ("List of devices attached\n", {}, None),
])
def test_chi_dung_may_ao_factory(output, names, expected):
    """Không bao giờ điều khiển điện thoại thật đang cắm vào máy."""
    assert android.pick_device(output, names.get) == expected


def test_kich_ban_dung_o_buoc_loi_dau_tien(tmp_path):
    phone = FakePhone(XML)
    phone.screenshot = lambda path: path.write_text("ảnh", encoding="utf-8")

    def bad():
        raise android.PhoneError("không thấy nút")

    results = android.run_steps([("một", lambda: None), ("hai", bad), ("ba", lambda: None)], phone, tmp_path)
    assert [(r.name, r.passed) for r in results] == [("một", True), ("hai", False)]
    assert "không thấy nút" in results[1].log
    assert sorted(p.name for p in tmp_path.iterdir()) == ["android-1.png", "android-2.png"]


def test_cho_adb_nhan_ra_may_ao_dang_mo():
    """Kết luận quá sớm thì sẽ mở máy ảo thứ hai cùng tên và lỗi."""
    answers = iter([None, None, "emulator-5554"])
    assert android.first_device(lambda: next(answers)) == "emulator-5554"
    assert android.first_device(lambda: None, seconds=0) is None


def test_adb_treo_thi_bao_ro(monkeypatch):
    monkeypatch.setattr(android.process, "run", lambda *a, **k: android.process.Finished(None, "", ""))
    with pytest.raises(android.PhoneError, match="kill-server"):
        android.list_devices("adb")


@pytest.mark.parametrize("state,blocked", [("STATE : 4  RUNNING", True), ("STATE : 1  STOPPED", False), ("", False)])
def test_khong_mo_may_ao_khi_vanguard_dang_chay(monkeypatch, state, blocked):
    monkeypatch.setattr(android.process, "run", lambda *a, **k: android.process.Finished(0, state, ""))
    if blocked:
        with pytest.raises(android.PhoneError, match="Vanguard"):
            android.check_vanguard()
    else:
        android.check_vanguard()


@pytest.mark.parametrize("answers", [True, False])
def test_tat_may_ao_dung_cach(answers):
    calls = []

    class Emulator:
        def wait(self, timeout):
            calls.append("đợi")
            if not answers:
                raise android.subprocess.TimeoutExpired("emulator", timeout)

    phone = FakePhone(XML)
    phone.command = lambda *args, **kwargs: calls.append(args)
    android.shut_down(phone, Emulator())  # không tắt được thì để background() dừng
    assert calls == [("emu", "kill"), "đợi"]


def test_khong_doc_duoc_man_hinh_thi_bao_ly_do():
    phone = FakePhone("ERROR: null root node returned by UiTestAutomationBridge.")
    with pytest.raises(android.PhoneError, match="null root node"):
        phone.wait("login-email", timeout=0)


def test_khong_tu_mo_may_ao(monkeypatch, tmp_path):
    """Mở máy ảo từng làm sập máy tính, nên phải được yêu cầu rõ."""
    monkeypatch.setattr(android, "_listening", lambda port: True)
    monkeypatch.setattr(android, "first_device", lambda device: None)
    monkeypatch.setattr(android.process, "background", lambda *a, **k: pytest.fail("đã mở máy ảo"))
    with pytest.raises(android.PhoneError, match="không tự mở"):
        with android.phone_ready(tmp_path, tmp_path):
            pass
