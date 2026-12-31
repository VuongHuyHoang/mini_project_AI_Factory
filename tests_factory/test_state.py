import pytest

from factory import state


def test_chi_mot_chuong_trinh_duoc_chay(tmp_path):
    with state.only_one(tmp_path / "runs"):
        with pytest.raises(state.RunError):
            with state.only_one(tmp_path / "runs"):
                pass
    with state.only_one(tmp_path / "runs"):
        pass


SPEC = {"features": [{"name": "a", "x": 1}, {"name": "b", "x": 1}]}


@pytest.fixture
def run(tmp_path):
    run = state.Run.create(tmp_path, "mock", "App công việc")
    run.set_spec(SPEC)
    return run


def test_ghi_roi_doc_lai(run, tmp_path):
    run.data["calls"]["antigravity"] = 3
    run.save()
    again = state.Run.load(tmp_path, run.id)
    assert again.data == run.data and again.folder == tmp_path / run.id
    assert not list(run.folder.glob("*.partial"))


@pytest.mark.parametrize("name", ["../x", "..", "a\\b", "", "C:/x", "20261230-101010/.."])
def test_run_id_la(tmp_path, name):
    with pytest.raises(state.RunError):
        state.Run.load(tmp_path, name)


def test_hai_lan_chay_cung_giay_khong_trung(tmp_path):
    assert len({state.Run.create(tmp_path, "mock", "x").id for _ in range(3)}) == 3


@pytest.mark.parametrize("text", ["hỏng", "[]", "{}"])
def test_state_hong_thi_bao_loi_va_khong_tao_moi(run, tmp_path, text):
    path = run.folder / "state.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(state.RunError):
        state.Run.load(tmp_path, run.id)
    assert path.read_text(encoding="utf-8") == text


def test_dac_ta_bi_sua_sau_khi_duyet(run):
    with pytest.raises(state.SpecChanged):
        run.approved_spec()  # chưa duyệt
    run.approve()
    assert run.approved_spec() == SPEC
    for text in ('{"features": []}', "hỏng"):
        (run.folder / "spec.json").write_text(text, encoding="utf-8")
        with pytest.raises(state.SpecChanged):
            run.approved_spec()


def test_dac_ta_moi_chi_lam_lai_chuc_nang_bi_doi(run):
    run.approve()
    assert [f["status"] for f in run.data["features"]] == ["pending", "pending"]
    for feature in run.data["features"]:
        feature.update(status="done", coder_calls=2)
    run.set_spec({"features": [{"name": "b", "x": 2}, {"name": "c", "x": 1}, {"name": "a", "x": 1}]})
    assert run.data["spec_version"] == 2 and run.data["spec_hash"] is None and run.data["status"] == "needs_approval"
    run.approve()
    assert [(f["name"], f["status"], f["coder_calls"]) for f in run.data["features"]] == [
        ("b", "pending", 0), ("c", "pending", 0), ("a", "done", 2)]


def test_biet_dang_lam_lan_chay_nao_ma_khong_lay_khoa(tmp_path):
    assert state.running_id(tmp_path) is None
    with state.only_one(tmp_path, "20260101-000000"):
        assert state.running_id(tmp_path) == "20260101-000000"
    assert state.running_id(tmp_path) is None


def test_ghi_duoc_khi_chuong_trinh_khac_dang_doc(tmp_path):
    import threading
    path = tmp_path / "a.json"
    state.write_json(path, 1)
    file = open(path)
    threading.Timer(0.3, file.close).start()
    state.write_json(path, 2)
    assert path.read_text().strip() == "2"
