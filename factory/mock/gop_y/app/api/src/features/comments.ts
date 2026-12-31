// Bình luận dưới góp ý. Ai xem được góp ý thì xem và viết được, người viết và admin được sửa, xóa.
import { FieldError, HttpError, type Context, type Feature } from "../feature.ts";
import { checkParent, ownerName, requireParent } from "../parent.ts";
import { readId, requireText } from "../validate.ts";

type Comment = { id: number; parentId: number; content: string; createdAt: string; ownerId: number; ownerName: string };

const SELECT = `SELECT c.id, c.parent_id AS parentId, c.content, c.created_at AS createdAt, c.owner_id AS ownerId, u.name AS ownerName
  FROM comments c JOIN users u ON u.id = c.owner_id`;

function findComment(context: Context): Comment {
  const comment = context.db.prepare(`${SELECT} WHERE c.id = ?`).get(readId(context.params)) as Comment | undefined;
  if (!comment) throw new HttpError(404, "Không tìm thấy");
  checkParent(context, "comments", comment.parentId);
  return comment;
}

/** Bình luận mà người gọi được sửa và xóa. */
function findOwnComment(context: Context): Comment {
  const comment = findComment(context);
  if (comment.ownerId !== context.user.id && context.user.role !== "admin") throw new HttpError(403, "Bạn không có quyền làm việc này");
  return comment;
}

export default {
  schema: `
    CREATE TABLE IF NOT EXISTS comments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      parent_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
      content TEXT NOT NULL,
      created_at TEXT NOT NULL,
      owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
    );
  `,
  routes: [
    {
      method: "GET",
      path: "/",
      handler: (context) => {
        const parentId = requireParent(context, "comments", "query");
        return { status: 200, data: context.db.prepare(`${SELECT} WHERE c.parent_id = ? ORDER BY c.id DESC`).all(parentId) };
      },
    },
    {
      method: "POST",
      path: "/",
      handler: (context) => {
        const { db, user, body } = context;
        const parentId = requireParent(context, "comments", "body");
        const content = requireText(body, "content", 1000);
        const createdAt = new Date().toISOString();
        const { lastInsertRowid } = db
          .prepare("INSERT INTO comments (parent_id, content, created_at, owner_id) VALUES (?, ?, ?, ?)")
          .run(parentId, content, createdAt, user.id);
        return { status: 201, data: { id: Number(lastInsertRowid), parentId, content, createdAt, ownerId: user.id, ownerName: ownerName(db, user.id) } };
      },
    },
    { method: "GET", path: "/:id", handler: (context) => ({ status: 200, data: findComment(context) }) },
    {
      method: "PUT",
      path: "/:id",
      handler: (context) => {
        const comment = findOwnComment(context);
        const { db, body } = context;
        if (body.parentId !== undefined) throw new FieldError("parentId", "Không đổi được {field}");
        const content = body.content === undefined ? comment.content : requireText(body, "content", 1000);
        db.prepare("UPDATE comments SET content = ? WHERE id = ?").run(content, comment.id);
        return { status: 200, data: { ...comment, content } };
      },
    },
    {
      method: "DELETE",
      path: "/:id",
      handler: (context) => {
        context.db.prepare("DELETE FROM comments WHERE id = ?").run(findOwnComment(context).id);
        return { status: 204 };
      },
    },
  ],
} satisfies Feature;
