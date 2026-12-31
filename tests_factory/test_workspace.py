import json
import subprocess

import pytest

from factory import workspace

FEATURE = "tasks"


def write(root, files):
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes().decode("utf-8", "replace") for p in root.rglob("*") if p.is_file()}


BASE = {"api/src/app.ts": "gốc", "api/src/features/notes.ts": "gốc", "client/src/nav.ts": "gốc", "client/app/login.tsx": "gốc"}


@pytest.fixture
def pair(tmp_path):
    app, saved = tmp_path / "app", tmp_path / "saved"
    write(app, BASE)
    workspace.backup(app, saved)
    return app, saved


def test_create_app_chi_chep_ma_nguon(tmp_path):
    app = tmp_path / "app"
    workspace.create_app(app)
    files = tree(app)
    assert {"api/src/app.ts", "client/app/(app)/notes/[id].tsx", "client/package-lock.json",
            "e2e/notes.spec.ts", "HUONG_DAN_AGENT.md"} <= files.keys()
    assert not any("node_modules" in path or "/dist/" in path or path.endswith(".db") for path in files)


def test_create_app_tu_choi_thu_muc_co_file(tmp_path):
    write(tmp_path, {"cua-toi.txt": "x"})
    with pytest.raises(FileExistsError):
        workspace.create_app(tmp_path)
    assert tree(tmp_path) == {"cua-toi.txt": "x"}


@pytest.mark.parametrize("path,ok", [
    ("api/src/features/tasks.ts", True),
    ("api/test/tasks.test.ts", True),
    ("client/app/(app)/tasks/index.tsx", True),
    ("client/app/(app)/tasks/sub/[id].tsx", True),
    ("client/src/nav.ts", False),  # factory tự sinh
    ("client/app/(app)/tasks/../../login.tsx", False),
    ("client/app/(app)/tasks/package.json", False),
    ("client/app/(app)/tasks2/index.tsx", False),
    ("client/app/tasks/index.tsx", False),
    ("api/src/features/notes.ts", False),
    ("api/src/features/tasks.ts/x.ts", False),
    ("api/src/app.ts", False),
    ("e2e/tasks.spec.ts", False),
])
def test_allowed(path, ok):
    assert workspace.allowed(path, FEATURE) is ok


@pytest.mark.parametrize("name", ["", "auth", "Tasks", "../x", "a/b", "tasks.ts", "x" * 41, "con", "app", "login", "register", "hidden"])
def test_ten_chuc_nang_khong_hop_le(name):
    with pytest.raises(ValueError):
        workspace.allowed("client/src/nav.ts", name)


def test_restore_locked(pair):
    app, saved = pair
    mine = {"api/src/features/tasks.ts": "mới", "client/app/(app)/tasks/index.tsx": "mới"}
    write(app, mine | {"client/src/nav.ts": "bị sửa", "api/src/app.ts": "bị sửa", "api/node_modules/fake/index.js": "lạ", "client/.env": "lạ"})
    (app / "client/app/login.tsx").unlink()
    write(app, {"client/node_modules/a/index.js": "thư viện", "client/dist/index.html": "bản build"})

    changed = workspace.restore_locked(app, saved, FEATURE)

    assert changed == ["api/node_modules/fake/index.js", "api/src/app.ts", "client/.env", "client/app/login.tsx", "client/src/nav.ts"]
    assert tree(app) == BASE | mine | {"client/node_modules/a/index.js": "thư viện", "client/dist/index.html": "bản build"}
    assert not (app / "api/node_modules").exists()
    assert workspace.restore_locked(app, saved, FEATURE) == []


def test_restore_locked_khi_file_bi_thay_bang_thu_muc(pair):
    app, saved = pair
    (app / "api/src/app.ts").unlink()
    write(app, {"api/src/app.ts/x.ts": "lạ"})
    assert workspace.restore_locked(app, saved, FEATURE) == ["api/src/app.ts", "api/src/app.ts/x.ts"]
    assert tree(app) == BASE


@pytest.mark.parametrize("place", ["api/src", "client/app/(app)/tasks", "client/dist"])
def test_restore_locked_go_lien_ket_ra_ngoai(pair, tmp_path, place):
    app, saved = pair
    outside = tmp_path / "outside"
    write(outside, {"app.ts": "không được đụng"})
    link = app / place
    if link.exists():
        link.rename(tmp_path / "old")
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], check=True, capture_output=True)
    assert place in workspace.restore_locked(app, saved, FEATURE)
    assert tree(outside) == {"app.ts": "không được đụng"}
    assert not link.is_junction() and tree(app) == BASE


def test_restore_locked_khong_ghi_qua_hard_link(pair, tmp_path):
    app, saved = pair
    outside = tmp_path / "outside.txt"
    outside.write_text("không được đụng", encoding="utf-8")
    (app / "api/src/app.ts").unlink()
    (app / "api/src/app.ts").hardlink_to(outside)
    assert workspace.restore_locked(app, saved, FEATURE) == ["api/src/app.ts"]
    assert outside.read_text(encoding="utf-8") == "không được đụng" and tree(app) == BASE


def test_restore_locked_xoa_duoc_file_chi_doc(pair):
    """`git init` và `git add` của agent để lại file chỉ đọc."""
    app, saved = pair
    write(app, {".git/objects/ab": "x"})
    (app / ".git/objects/ab").chmod(0o444)
    (app / "api/src/app.ts").chmod(0o444)
    assert workspace.restore_locked(app, saved, FEATURE) == [".git/objects/ab"]
    assert not (app / ".git").exists()


def test_chuc_nang_moi_khong_duoc_trung_voi_cai_da_co(pair):
    _, saved = pair
    workspace.check_new_feature(saved, "tasks")
    with pytest.raises(ValueError):
        workspace.check_new_feature(saved, "notes")


def test_dua_ca_app_ve_ban_da_luu(pair):
    app, saved = pair
    write(app, {"api/src/features/tasks.ts": "hỏng", "client/dist/index.html": "bản build"})
    assert workspace.restore_locked(app, saved) == ["api/src/features/tasks.ts"]
    assert tree(app) == BASE | {"client/dist/index.html": "bản build"}


def test_menu_sinh_tu_dac_ta(tmp_path):
    app = tmp_path / "app"
    workspace.create_app(app)
    title = 'Việc "gấp" </script> \\ `${x}`'
    workspace.write_nav(app, [{"name": "tasks", "title": title, "description": "Mô tả"}])
    code = "const { NAV } = await import(process.argv[1]); console.log(JSON.stringify(NAV))"
    done = subprocess.run(["node", "--input-type=module", "-e", code, (app / "client/src/nav.ts").as_uri()],
                          capture_output=True, encoding="utf-8", check=True)
    assert json.loads(done.stdout) == [{"href": "/tasks", "title": title, "description": "Mô tả", "testID": "nav-tasks"}]


def test_ten_hien_thi_sinh_tu_dac_ta(tmp_path):
    app = tmp_path / "app"
    workspace.create_app(app)
    label = 'Mức "ưu tiên" </script> `${x}`'
    workspace.write_labels(app, [{"name": "tasks", "fields": [{"name": "level", "label": label}]}])
    code = "import(process.argv[1]).then((m) => console.log(JSON.stringify(m.LABELS)))"
    done = subprocess.run(["node", "--input-type=module", "-e", code, (app / "api/src/labels.ts").as_uri()],
                          capture_output=True, encoding="utf-8")
    labels = json.loads(done.stdout)
    assert labels["tasks"] == {"level": label} and set(labels) == {"tasks", "auth", "notes"}
    assert not workspace.allowed("api/src/labels.ts", "tasks")
    workspace.write_labels(app, [], sample=False)
    assert "notes" not in (app / "api/src/labels.ts").read_text(encoding="utf-8")


def test_ten_app(tmp_path):
    app = tmp_path / "app"
    workspace.create_app(app)
    workspace.set_app_name(app, 'Công việc "A"')
    data = json.loads((app / "client/app.json").read_text(encoding="utf-8"))
    assert data["expo"]["name"] == 'Công việc "A"' and data["expo"]["web"]["output"] == "single"


def test_bo_chuc_nang_mau(tmp_path):
    app = tmp_path / "app"
    workspace.create_app(app)
    workspace.remove_sample(app)
    workspace.write_nav(app, [])
    workspace.write_labels(app, [], sample=False)
    files = tree(app)
    assert "api/test/auth.test.ts" in files and "HUONG_DAN_AGENT.md" not in files
    assert [name for name, text in files.items() if "notes" in name or "notes" in text] == []


FORMAT = (workspace.TEMPLATE / "client/src/ui/format.ts").as_uri()


@pytest.mark.parametrize("call,expected", [
    ('readInteger("1250000")', 1250000), ('readInteger(" 1.250.000 ")', 1250000), ('readInteger("1 250 000")', 1250000),
    ('readInteger("1,250,000")', 1250000), ('readInteger("-5.000")', -5000), ('readInteger("0")', 0), ('readInteger("")', None),
    # Không chắc người dùng muốn gì thì gửi nguyên chữ, để API báo lỗi.
    ('readInteger("1.5")', "1.5"), ('readInteger("1.25")', "1.25"), ('readInteger("1.250,000")', "1.250,000"), ('readInteger("0.500")', "0.500"), ('readInteger("abc")', "abc"),
    ('readDate("31/12/2026")', "2026-12-31"), ('readDate(" 1/2/2026 ")', "2026-02-01"), ('readDate("31-12-2026")', "2026-12-31"),
    ('readDate("2026-12-31")', "2026-12-31"), ('readDate("")', None), ('readDate("31/02/2026")', "2026-02-31"), ('readDate("mai")', "mai"),
    ('showDate("2026-12-31")', "31/12/2026"), ('showDate(null)', ""), ('showInteger(1250000)', "1.250.000"), ('showInteger(-5000)', "-5.000"),
    ('showInteger(999)', "999"), ('showInteger(null)', ""),
])
def test_doc_va_hien_so_ngay(call, expected):
    code = f"import(process.argv[1]).then((m) => console.log(JSON.stringify(m.{call})))"
    done = subprocess.run(["node", "--input-type=module", "-e", code, FORMAT], capture_output=True, encoding="utf-8")
    assert json.loads(done.stdout) == expected, done.stderr


GOP_Y = workspace.TEMPLATE.parent / "mock/gop_y"


def related():
    from factory import architect, spec
    from factory.agents.mock import MockAnalyst
    draft = spec.parse_spec((GOP_Y / "spec.json").read_text(encoding="utf-8"), draft=True).data
    return spec.linked(architect.design("góp ý", draft, [MockAnalyst()]).spec)


def test_sinh_quan_he(tmp_path):
    app = tmp_path / "app"
    workspace.create_app(app)
    before = {name: (app / name).read_text(encoding="utf-8") for name in ("api/src/relations.ts", "client/src/parts/index.tsx")}
    posts, comments, votes = related()
    workspace.write_relations(app, [posts, comments])
    index = (app / "client/src/parts/index.tsx").read_text(encoding="utf-8")
    assert 'import part0 from "./comments";' in index and '"posts": [part0],' in index and "votes" not in index
    assert '"comments": {"parent": "posts", "kind": "child", "visibility": "shared", "adminManages": true}' in (app / "api/src/relations.ts").read_text(encoding="utf-8")
    assert workspace.is_part(app, "comments") and not workspace.is_part(app, "votes") and not workspace.is_part(app, "posts")
    part = app / "client/src/parts/comments.tsx"
    assert part.read_text(encoding="utf-8").startswith(workspace.STUB)
    part.write_text("bài thật", encoding="utf-8")
    workspace.write_relations(app, [posts, comments, votes])
    assert part.read_text(encoding="utf-8") == "bài thật" 
    index = (app / "client/src/parts/index.tsx").read_text(encoding="utf-8")
    assert "[part0, part1]" in index and 'part0 from "./votes"' in index  # bật tắt đứng trước
    workspace.write_relations(app, [])
    assert before == {name: (app / name).read_text(encoding="utf-8") for name in before}


def test_menu_khong_co_chuc_nang_con_va_nhan_cua_muc_cha(tmp_path):
    workspace.create_app(tmp_path / "app")
    workspace.write_nav(tmp_path / "app", related())
    workspace.write_labels(tmp_path / "app", related())
    nav = (tmp_path / "app/client/src/nav.ts").read_text(encoding="utf-8")
    assert "nav-posts" in nav and "nav-comments" not in nav and "nav-votes" not in nav
    assert '"comments": {"parentId": "Góp ý", "content": "Nội dung"}' in (tmp_path / "app/api/src/labels.ts").read_text(encoding="utf-8")


def test_phan_giao_dien_cua_chuc_nang_khac_bi_khoa():
    assert workspace.allowed("client/src/parts/comments.tsx", "comments")
    assert not workspace.allowed("client/src/parts/comments.tsx", "votes") and not workspace.allowed("client/src/parts/index.tsx", "comments")


def test_chuc_nang_khong_de_len_test_cua_bo_khung():
    for file in (workspace.TEMPLATE / "api/test").glob("*.test.ts"):
        name = file.name.removesuffix(".test.ts")
        assert name == workspace.SAMPLE or name in workspace.RESERVED, name


def test_show_time():
    now = 'Date.parse("2026-12-31T10:00:00Z")'
    ago = {"0": "Vừa xong", "-120": "Vừa xong", "59": "Vừa xong", "60": "1 phút trước", "3599": "59 phút trước", "3600": "1 giờ trước", "86399": "23 giờ trước"}
    code = (f"const {{ showTime }} = await import(process.argv[1]); const now = {now};"
            f"for (const s of {json.dumps(list(ago))}) console.log(showTime(new Date(now - s * 1000).toISOString(), now));"
            'console.log(/^\\d\\d\\/12\\/2026 \\d\\d:\\d\\d$/.test(showTime("2026-12-05T03:05:00Z", now)), showTime("hỏng", now) === "", /2027/.test(showTime("2027-01-09T03:05:00Z", now)));')
    done = subprocess.run(["node", "--input-type=module", "-e", code, FORMAT], capture_output=True, encoding="utf-8")
    assert done.stdout.splitlines() == [*ago.values(), "true true true"], done.stderr
