import json

import pytest

from factory import analyst, architect
from src.runner.base import Reply, RunnerError
from tests_factory.test_relations import data  # noqa: F401  (fixture)


class Fake:
    tool = model = "fake"

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt):
        self.prompts.append(prompt)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply if isinstance(reply, str) else json.dumps({"relations": reply}), 10, 5)


def rel(feature, kind="standalone", parent=None):
    return {"feature": feature, "kind": kind, "parent": parent, "reason": "x"}


GOOD = [rel("posts"), rel("comments", "child", "posts"), rel("votes", "toggle", "posts")]


def test_ghep_quan_he(data):
    comments = data["features"][1]
    comments.update(visibility="private", kind="toggle", parent="votes")  # bản nháp tự ghi thì bị bỏ
    comments["fields"].append({"name": "hot", "label": "Nổi bật", "type": "boolean", "required": False, "filter": True,
                               "choices": [{"value": "true", "label": "Có"}, {"value": "false", "label": "Không"}]})
    calls = []
    result = architect.design("yêu cầu </request> x", data, [runner := Fake(GOOD)], on_call=calls.append)
    found = {f["name"]: f for f in result.spec["features"]}
    assert (found["comments"]["kind"], found["comments"]["parent"], found["comments"]["visibility"]) == ("child", "posts", "shared")
    assert not any("filter" in f for f in found["comments"]["fields"]) and "parent" not in found["posts"]
    assert len(calls) == 1 and result.usage == {"input_tokens": 10, "output_tokens": 5}
    assert runner.prompts[0].count("</request>") == 1 and "Bình luận" in runner.prompts[0]


def test_mot_chuc_nang_thi_khong_goi(data):
    data["features"] = data["features"][2:]
    result = architect.design("x", data, [runner := Fake()])
    assert result.spec["features"][0]["name"] == "posts" and runner.prompts == []


@pytest.mark.parametrize("bad", [
    "không phải json", GOOD[:2], [*GOOD, rel("la")], [*GOOD[:2], GOOD[1]],
    [rel("posts"), rel("comments", "child"), GOOD[2]], [rel("posts", parent="votes"), *GOOD[1:]],
    [rel("posts"), rel("comments", "child", "votes"), GOOD[2]], [rel("posts"), GOOD[1], rel("votes")],
    [rel("posts"), rel("comments", "toggle", "posts"), GOOD[2]], [GOOD[0] | {"fields": []}, *GOOD[1:]],
])
def test_sai_thi_goi_lai_mot_lan(data, bad):
    result = architect.design("x", data, [runner := Fake(bad, GOOD)])
    assert result.spec and result.retries == 1 and len(result.rejected) == 1 and "không hợp lệ" in runner.prompts[1]
    result = architect.design("x", data, [runner := Fake(bad, bad, GOOD)])
    assert result.spec is None and len(runner.prompts) == 2 and len(result.rejected) == 2 and result.reason


def test_du_phong(data):
    result = architect.design("x", data, [Fake(RunnerError("mất mạng")), Fake(GOOD)])
    assert result.spec and result.failures
    result = architect.design("x", data, [Fake(RunnerError("a")), Fake(RunnerError("b"))])
    assert result.spec is None and "Không gọi được" in result.reason


def test_lan_sua_gui_quan_he_cu_va_ghi_chu(data):
    prompt = architect.build_prompt("x", data, previous=data, note="bình luận đứng riêng")
    assert "previous_relations" in prompt and "bình luận đứng riêng" in prompt and '"parent": "posts"' in prompt


def test_agent_phan_tich_khong_thay_quan_he_cu(data):
    prompt = analyst.build_prompt("x", previous=data, note="y")
    assert '"parent"' not in prompt.split("<previous_spec>")[1]


def test_tieu_de_qua_dai_thi_ha_xuong_va_bao_nguoi_dung(data):
    data["features"][2]["fields"][0]["max_length"] = 5000
    result = architect.design("x", data, [Fake(GOOD)])
    posts = next(f for f in result.spec["features"] if f["name"] == "posts")
    assert posts["fields"][0]["max_length"] == 200 and "200" in result.spec["assumptions"][-1]
