// Quan hệ với mục cha, ví dụ bình luận thuộc về bài viết. Không xem được mục cha thì không làm được gì với phần gắn vào nó.
import type { DatabaseSync } from "node:sqlite";
import { FieldError, HttpError, type Context } from "./feature.ts";
import { RELATIONS } from "./relations.ts";

/** Ném 404 nếu mục cha không có, hoặc người gọi không được xem nó. child là tên chức năng đang viết. */
export function checkParent({ db, user }: Context, child: string, parentId: number): void {
  const relation = RELATIONS[child];
  if (!relation) throw new Error(`Chức năng ${child} không có mục cha`);
  const row = db.prepare(`SELECT owner_id AS ownerId FROM "${relation.parent.replaceAll("-", "_")}" WHERE id = ?`).get(parentId);
  const visible = relation.visibility === "shared" || row?.ownerId === user.id || (relation.adminManages && user.role === "admin");
  if (!row || !visible) throw new HttpError(404, "Không tìm thấy");
}

/** Đọc parentId từ body, ?parentId= hoặc /:parentId, rồi kiểm tra như checkParent. Thiếu hoặc sai kiểu: 400, riêng trên đường dẫn: 404. */
export function requireParent(context: Context, child: string, from: "body" | "query" | "params"): number {
  const id = from === "body" ? context.body.parentId
    : readNumber(from === "query" ? context.query.getAll("parentId") : [context.params.parentId ?? ""]);
  if (typeof id !== "number" || !Number.isSafeInteger(id) || id < 1) {
    if (from === "params") throw new HttpError(404, "Không tìm thấy");
    throw new FieldError("parentId", "{field} phải là id của một mục");
  }
  checkParent(context, child, id);
  return id;
}

function readNumber(values: string[]): number | null {
  return values.length === 1 && /^[1-9]\d{0,14}$/.test(values[0]!) ? Number(values[0]) : null;
}

/** Tên người tạo, để trả về trong trường ownerName. */
export function ownerName(db: DatabaseSync, ownerId: number): string {
  return String(db.prepare("SELECT name FROM users WHERE id = ?").get(ownerId)?.name ?? "");
}
