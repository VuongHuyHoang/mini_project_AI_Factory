// Góp ý. Mọi người đều đọc được, người viết và admin được sửa, xóa.
import { HttpError, type Context, type Feature } from "../feature.ts";
import { ownerName } from "../parent.ts";
import { optionalChoice, readFilter, readId, requireText, requireValue } from "../validate.ts";

type Post = { id: number; title: string; content: string; category: string; createdAt: string; ownerId: number; ownerName: string };

const CATEGORIES = ["moi-truong", "quy-trinh", "phuc-loi"];
const SELECT = `SELECT p.id, p.title, p.content, p.category, p.created_at AS createdAt, p.owner_id AS ownerId, u.name AS ownerName
  FROM posts p JOIN users u ON u.id = p.owner_id`;

function findPost({ db, params }: Context): Post {
  const post = db.prepare(`${SELECT} WHERE p.id = ?`).get(readId(params));
  if (!post) throw new HttpError(404, "Không tìm thấy");
  return post as Post;
}

/** Góp ý mà người gọi được sửa và xóa. */
function findOwnPost(context: Context): Post {
  const post = findPost(context);
  if (post.ownerId !== context.user.id && context.user.role !== "admin") throw new HttpError(403, "Bạn không có quyền làm việc này");
  return post;
}

export default {
  schema: `
    CREATE TABLE IF NOT EXISTS posts (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      content TEXT NOT NULL,
      category TEXT NOT NULL,
      created_at TEXT NOT NULL,
      owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
    );
  `,
  routes: [
    {
      method: "GET",
      path: "/",
      handler: ({ db, query }) => {
        const category = readFilter(query, "category", CATEGORIES);
        const data = category === undefined
          ? db.prepare(`${SELECT} ORDER BY p.id DESC`).all()
          : db.prepare(`${SELECT} WHERE p.category = ? ORDER BY p.id DESC`).all(category);
        return { status: 200, data };
      },
    },
    {
      method: "POST",
      path: "/",
      handler: ({ db, user, body }) => {
        const title = requireText(body, "title", 200);
        const content = requireText(body, "content", 5000);
        const category = requireValue(optionalChoice(body, "category", CATEGORIES, null), "category");
        const createdAt = new Date().toISOString();
        const { lastInsertRowid } = db
          .prepare("INSERT INTO posts (title, content, category, created_at, owner_id) VALUES (?, ?, ?, ?, ?)")
          .run(title, content, category, createdAt, user.id);
        return { status: 201, data: { id: Number(lastInsertRowid), title, content, category, createdAt, ownerId: user.id, ownerName: ownerName(db, user.id) } };
      },
    },
    { method: "GET", path: "/:id", handler: (context) => ({ status: 200, data: findPost(context) }) },
    {
      method: "PUT",
      path: "/:id",
      handler: (context) => {
        const post = findOwnPost(context);
        const { db, body } = context;
        const title = body.title === undefined ? post.title : requireText(body, "title", 200);
        const content = body.content === undefined ? post.content : requireText(body, "content", 5000);
        const category = requireValue(optionalChoice(body, "category", CATEGORIES, post.category), "category");
        db.prepare("UPDATE posts SET title = ?, content = ?, category = ? WHERE id = ?").run(title, content, category, post.id);
        return { status: 200, data: { ...post, title, content, category } };
      },
    },
    {
      method: "DELETE",
      path: "/:id",
      handler: (context) => {
        context.db.prepare("DELETE FROM posts WHERE id = ?").run(findOwnPost(context).id);
        return { status: 204 };
      },
    },
  ],
} satisfies Feature;
