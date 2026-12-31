// Ủng hộ góp ý, mỗi người một lần.
import type { Context, Feature, Reply } from "../feature.ts";
import { requireParent } from "../parent.ts";

function state({ db, user }: Context, parentId: number): Reply {
  const row = db.prepare("SELECT count(*) AS count, coalesce(max(owner_id = ?), 0) AS mine FROM votes WHERE parent_id = ?").get(user.id, parentId)!;
  return { status: 200, data: { count: row.count, mine: row.mine === 1 } };
}

export default {
  schema: `
    CREATE TABLE IF NOT EXISTS votes (
      parent_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
      owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      UNIQUE (parent_id, owner_id)
    );
  `,
  routes: [
    { method: "GET", path: "/", handler: (context) => state(context, requireParent(context, "votes", "query")) },
    {
      method: "PUT",
      path: "/:parentId",
      handler: (context) => {
        const parentId = requireParent(context, "votes", "params");
        context.db.prepare("INSERT OR IGNORE INTO votes (parent_id, owner_id) VALUES (?, ?)").run(parentId, context.user.id);
        return state(context, parentId);
      },
    },
    {
      method: "DELETE",
      path: "/:parentId",
      handler: (context) => {
        const parentId = requireParent(context, "votes", "params");
        context.db.prepare("DELETE FROM votes WHERE parent_id = ? AND owner_id = ?").run(parentId, context.user.id);
        return state(context, parentId);
      },
    },
  ],
} satisfies Feature;
