import pytest

from factory import audit, state, stats


def quota(weekly, five=0.5):
    return [{"id": "gemini-weekly", "remaining": weekly}, {"id": "gemini-5h", "remaining": five}]


def checks(run, step, attempt, *bad, feature="tasks"):
    audit.write(run, step, feature=feature, attempt=attempt, decision="fail" if bad else "pass",
                checks=[{"name": "e2e", "passed": not bad, "seconds": 5.0}], reason=f"Lỗi ở bước {bad[0]}" if bad else None)


def call(run, role, attempt, left, status="ok", feature="tasks"):
    audit.write(run, role, feature=feature, attempt=attempt, status=status, seconds=10.0, usage={"total_tokens": 100},
                quota=left and quota(left))


@pytest.fixture
def run(tmp_path):
    run = state.Run.create(tmp_path, "real", "App công việc")
    audit.write(run, "quota", quota=quota(0.99))
    call(run, "tester", 1, 0.98)
    checks(run, "test_checks", 1)
    call(run, "coder", 1, 0.97)
    checks(run, "checks", 1, "e2e")
    call(run, "coder", 2, 0.95)
    checks(run, "checks", 2)
    return run


def test_so_lieu_cua_mot_chuc_nang(run):
    [row] = stats.collect([run])["rows"]
    assert (row["feature"], row["tester_calls"], row["coder_calls"], row["result"]) == ("tasks", 1, 2, "đạt sau 1 lần sửa")
    assert (row["agent_seconds"], row["check_seconds"], row["tokens"], row["failed_steps"]) == (30.0, 15.0, 300, ["e2e"])
    assert row["quota"]["gemini-weekly"] == {"used": pytest.approx(0.04), "unknown": 0}


def test_han_muc_vua_lam_moi_hoac_khong_doc_duoc(run):
    call(run, "coder", 3, 1.0)
    call(run, "coder", 4, None)
    call(run, "coder", 5, 0.99)
    [row] = stats.collect([run])["rows"]
    # Lần 3 hạn mức tăng, lần 4 không đọc được, lần 5 không biết phần của lần 4.
    assert row["quota"]["gemini-weekly"] == {"used": pytest.approx(0.04), "unknown": 3}
    assert "không rõ" in stats.render(stats.collect([run]))


def test_lan_goi_dau_khong_co_so_truoc_do(tmp_path):
    run = state.Run.create(tmp_path, "real", "x")
    call(run, "tester", 1, 0.98)
    [row] = stats.collect([run])["rows"]
    assert row["quota"]["gemini-weekly"] == {"used": 0, "unknown": 1} and row["result"] == "chưa đạt"


def test_het_han_muc_khong_tinh_la_mot_lan_viet(run):
    call(run, "coder", 3, 0.95, status="quota")
    assert stats.collect([run])["rows"][0]["coder_calls"] == 2


def test_can_them_luot(run):
    for attempt in (3, 4, 1):
        call(run, "coder", attempt, 0.95)
        checks(run, "checks", attempt, *([] if attempt == 1 else ["e2e"]))
    assert stats.collect([run])["rows"][0]["result"] == "đạt sau khi cho thêm lượt"


def test_lan_sua_theo_yeu_cau_tinh_rieng(run):
    audit.write(run, "fix", feature="tasks", decision="requested")
    call(run, "coder", 1, 0.94)
    checks(run, "checks", 1)
    audit.write(run, "fix", feature="tasks", decision="fixed")
    rows = stats.collect([run])["rows"]
    assert [(r["kind"], r["coder_calls"]) for r in rows] == [("tạo mới", 2), ("sửa", 1)]


def test_khong_cong_chung_mock_va_that(run, tmp_path):
    with pytest.raises(state.RunError, match="mock"):
        stats.collect([run, state.Run.create(tmp_path, "mock", "x")])


def test_chua_co_du_lieu(tmp_path):
    report = stats.collect([state.Run.create(tmp_path, "mock", "x")])
    text = stats.render(report)
    assert report["rows"] == [] and "chưa có chức năng nào" in text and "MOCK" in text


def test_trung_vi_va_lon_nhat(run, tmp_path):
    other = state.Run.create(tmp_path, "real", "y")
    audit.write(other, "quota", quota=quota(0.9))
    call(other, "tester", 1, 0.89)
    call(other, "coder", 1, 0.88)
    checks(other, "checks", 1)
    text = stats.render(stats.collect([run, other]))
    assert "| Token | 250 | 300 |" in text and "3,0% | 4,0%" in text and "cao nhất có thể" in text


def test_moi_lan_fix_la_mot_dong(run):
    for left in (0.94, 0.93):
        audit.write(run, "fix", feature="tasks", decision="requested")
        call(run, "coder", 1, left)
        checks(run, "checks", 1)
        audit.write(run, "fix", feature="tasks", decision="fixed")
    assert [r["result"] for r in stats.collect([run])["rows"]] == ["đạt sau 1 lần sửa", "đạt ngay", "đạt ngay"]


def test_trung_vi_chi_tinh_chuc_nang_da_dat(run):
    call(run, "tester", 1, 0.94, feature="events")
    text = stats.render(stats.collect([run]))
    assert "tính trên 1 chức năng đã đạt" in text and "| Token | 300 | 300 |" in text and "1 chức năng chưa đạt không được tính" in text
