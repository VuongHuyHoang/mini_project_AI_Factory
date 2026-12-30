// Chức năng mẫu: ghi chú cá nhân. Admin xem được mọi ghi chú.
import { HttpError, type Context, type Feature } from "../feature.ts";
import { optionalText, readId, requireText } from "../validate.ts";

type Note = { id: number; title: string; body: string; createdAt: string; ownerId: number };

const COLUMNS = "id, title, body, created_at AS createdAt, owner_id AS ownerId";

/** Ghi chú của người khác trả 404 như không tồn tại, để không lộ là nó có thật. */
function findNote({ db, user, params }: Context): Note {
  const note = db.prepare(`SELECT ${COLUMNS} FROM notes WHERE id = ? AND (owner_id = ? OR ?)`)
    .get(readId(params), user.id, Number(user.role === "admin"));
  if (!note) throw new HttpError(404, "Không tìm thấy");
  return note as Note;
}

export default {
  schema: `
    CREATE TABLE IF NOT EXISTS notes (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      body TEXT NOT NULL,
      created_at TEXT NOT NULL,
      owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
    );
  `,
  routes: [
    {
      method: "GET",
      path: "/",
      handler: ({ db, user }) => ({
        status: 200,
        data: db.prepare(`SELECT ${COLUMNS} FROM notes WHERE owner_id = ? OR ? ORDER BY id DESC`)
          .all(user.id, Number(user.role === "admin")),
      }),
    },
    {
      method: "POST",
      path: "/",
      handler: ({ db, user, body }) => {
        const title = requireText(body, "title", 200);
        const text = optionalText(body, "body", 10_000, "");
        const createdAt = new Date().toISOString();
        const { lastInsertRowid } = db
          .prepare("INSERT INTO notes (title, body, created_at, owner_id) VALUES (?, ?, ?, ?)")
          .run(title, text, createdAt, user.id);
        return { status: 201, data: { id: Number(lastInsertRowid), title, body: text, createdAt, ownerId: user.id } };
      },
    },
    { method: "GET", path: "/:id", handler: (context) => ({ status: 200, data: findNote(context) }) },
    {
      method: "PUT",
      path: "/:id",
      handler: (context) => {
        const note = findNote(context);
        const { db, body } = context;
        const title = body.title === undefined ? note.title : requireText(body, "title", 200);
        const text = optionalText(body, "body", 10_000, note.body);
        db.prepare("UPDATE notes SET title = ?, body = ? WHERE id = ?").run(title, text, note.id);
        return { status: 200, data: { ...note, title, body: text } };
      },
    },
    {
      method: "DELETE",
      path: "/:id",
      handler: (context) => {
        context.db.prepare("DELETE FROM notes WHERE id = ?").run(findNote(context).id);
        return { status: 204 };
      },
    },
  ],
} satisfies Feature;
