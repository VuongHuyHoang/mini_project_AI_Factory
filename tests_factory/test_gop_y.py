"""App góp ý soạn sẵn: bài test phải bắt được các lỗi dễ gặp ở dữ liệu có quan hệ. Chỉ chạy API nên không cần cài thư viện."""
import json

import pytest

from factory import checks, spec, workspace
from tests_factory.test_workspace import GOP_Y, related

NAMES = ("posts", "comments", "votes")


@pytest.fixture
def app(tmp_path):
    app = tmp_path / "app"
    workspace.create_app(app)
    workspace.write_relations(app, related())
    workspace.write_labels(app, related())
    for name in NAMES:
        workspace.keep_feature(GOP_Y / "app", app, name)
    checks.place_tests(app, GOP_Y / "tests", NAMES)
    return app


def edit(app, name, old, new):
    path = app / f"api/src/features/{name}.ts"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def failing(app, file):
    check = checks._one_api_test(app, "x", file)
    return "" if check.passed else check.log


def test_app_mau_dat(app):
    for name in NAMES:
        assert not failing(app, f"dac-ta-{name}.test.ts"), name
    assert not failing(app, "tables.test.ts")


@pytest.mark.parametrize("name,old,new,code", [
    ("comments", " ON DELETE CASCADE,\n      content", ",\n      content", "A7"),
    ("comments", "WHERE c.parent_id = ?", "WHERE c.parent_id > 0 OR c.parent_id = ?", "A4"),
    ("votes", ",\n      UNIQUE (parent_id, owner_id)", "", "A1, A2"),
    ("comments", 'if (comment.ownerId !== context.user.id && context.user.role !== "admin")', "if (false)", "A8"),
])
def test_bat_loi_cai_san(app, name, old, new, code):
    edit(app, name, old, new)
    assert f"{code}" in failing(app, f"dac-ta-{name}.test.ts").split("Các test lỗi:")[-1]


@pytest.mark.parametrize("name,old,new,word", [
    ("comments", "REFERENCES posts(id) ON DELETE CASCADE", "REFERENCES posts(id)", "ON DELETE CASCADE"),
    ("votes", ",\n      UNIQUE (parent_id, owner_id)", "", "UNIQUE"),
    ("posts", "posts", "post_list", "không có bảng này"),
])
def test_bo_khung_tu_bat_loi_bang(app, name, old, new, word):
    edit(app, name, old, new)
    assert word in failing(app, "tables.test.ts")


def test_bai_rieng_tu_thi_binh_luan_cung_rieng_tu(app):
    """Quyền của mục con lấy từ quan hệ, kể cả khi code của mục con không đổi gì."""
    data = json.loads(json.dumps({"features": [{k: v for k, v in f.items() if k != "parent_feature"} for f in related()]}))
    data["features"][0].update(visibility="private", admin_manages=False)
    workspace.write_relations(app, spec.linked(data))
    (app / "api/test/rieng-tu.test.ts").write_text('''
import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";
test("riêng tư", () => withApp(async ({ call, signUp, signInAdmin }) => {
  const { token } = await signUp("an");
  const { data: post } = await call("POST", "/api/posts", { title: "A", content: "B", category: "quy-trinh" }, token);
  const { data: comment } = await call("POST", "/api/comments", { parentId: post.id, content: "C" }, token);
  const paths = [["GET", `/api/comments?parentId=${post.id}`], ["GET", `/api/comments/${comment.id}`], ["PUT", `/api/comments/${comment.id}`],
    ["DELETE", `/api/comments/${comment.id}`], ["GET", `/api/votes?parentId=${post.id}`], ["PUT", `/api/votes/${post.id}`], ["DELETE", `/api/votes/${post.id}`]] as const;
  for (const other of [await signUp("binh"), await signInAdmin()]) {
    for (const [method, path] of paths) assert.equal((await call(method, path, method === "PUT" ? {} : undefined, other.token)).status, 404, `${method} ${path}`);
    assert.equal((await call("POST", "/api/comments", { parentId: post.id, content: "D" }, other.token)).status, 404);
  }
  assert.deepEqual((await call("GET", `/api/comments?parentId=${post.id}`, undefined, token)).data, [comment]);
}));
''', encoding="utf-8")
    assert not failing(app, "rieng-tu.test.ts")
    edit(app, "comments", '  checkParent(context, "comments", comment.parentId);\n', "")
    assert "/api/comments/" in failing(app, "rieng-tu.test.ts")
