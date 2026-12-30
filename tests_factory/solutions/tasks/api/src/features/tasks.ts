// Quản lý công việc. Mỗi người chỉ thấy công việc của mình, kể cả admin.
import { HttpError, type Context, type Feature } from "../feature.ts";
import { optionalBoolean, readId, requireText } from "../validate.ts";

type Row = { id: number; title: string; done: number; createdAt: string; ownerId: number };

const COLUMNS = "id, title, done, created_at AS createdAt, owner_id AS ownerId";
const toTask = (row: unknown) => ({ ...(row as Row), done: (row as Row).done === 1 });

function findTask({ db, user, params }: Context) {
  const row = db.prepare(`SELECT ${COLUMNS} FROM tasks WHERE id = ? AND owner_id = ?`).get(readId(params), user.id);
  if (!row) throw new HttpError(404, "Không tìm thấy");
  return toTask(row);
}

export default {
  schema: `
    CREATE TABLE IF NOT EXISTS tasks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      done INTEGER NOT NULL,
      created_at TEXT NOT NULL,
      owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
    );
  `,
  routes: [
    {
      method: "GET",
      path: "/",
      handler: ({ db, user, query }) => {
        const done = query.get("done");
        if (done !== null && done !== "true" && done !== "false") throw new HttpError(400, "done phải là true hoặc false");
        const rows = done === null
          ? db.prepare(`SELECT ${COLUMNS} FROM tasks WHERE owner_id = ? ORDER BY id DESC`).all(user.id)
          : db.prepare(`SELECT ${COLUMNS} FROM tasks WHERE owner_id = ? AND done = ? ORDER BY id DESC`)
            .all(user.id, Number(done === "true"));
        return { status: 200, data: rows.map(toTask) };
      },
    },
    {
      method: "POST",
      path: "/",
      handler: ({ db, user, body }) => {
        const title = requireText(body, "title", 200);
        const done = optionalBoolean(body, "done", false);
        const createdAt = new Date().toISOString();
        const { lastInsertRowid } = db
          .prepare("INSERT INTO tasks (title, done, created_at, owner_id) VALUES (?, ?, ?, ?)")
          .run(title, Number(done), createdAt, user.id);
        return { status: 201, data: { id: Number(lastInsertRowid), title, done, createdAt, ownerId: user.id } };
      },
    },
    { method: "GET", path: "/:id", handler: (context) => ({ status: 200, data: findTask(context) }) },
    {
      method: "PUT",
      path: "/:id",
      handler: (context) => {
        const task = findTask(context);
        const { db, body } = context;
        const title = body.title === undefined ? task.title : requireText(body, "title", 200);
        const done = optionalBoolean(body, "done", task.done);
        db.prepare("UPDATE tasks SET title = ?, done = ? WHERE id = ?").run(title, Number(done), task.id);
        return { status: 200, data: { ...task, title, done } };
      },
    },
    {
      method: "DELETE",
      path: "/:id",
      handler: (context) => {
        context.db.prepare("DELETE FROM tasks WHERE id = ?").run(findTask(context).id);
        return { status: 204 };
      },
    },
  ],
} satisfies Feature;
