// API mẫu, lưu dữ liệu trong bộ nhớ. createApp() trả về http.Server chưa mở cổng.
import http from "node:http";

function send(res, status, data) {
  res.writeHead(status, { "content-type": "application/json; charset=utf-8" });
  res.end(data === undefined ? "" : JSON.stringify(data));
}

async function readJson(req) {
  let text = "";
  req.setEncoding("utf8");
  for await (const chunk of req) text += chunk;
  try {
    return JSON.parse(text) ?? {};
  } catch {
    return {};
  }
}

const hasText = (value) => typeof value === "string" && value.trim() !== "";

export function createApp() {
  const notes = new Map();
  let nextNoteId = 1;

  async function handleNotes(req, res, id) {
    if (id === undefined) {
      if (req.method === "GET") return send(res, 200, [...notes.values()]);
      if (req.method === "POST") {
        const body = await readJson(req);
        if (!hasText(body.text)) return send(res, 400, { error: "Thiếu text" });
        const note = { id: nextNoteId++, text: body.text.trim() };
        notes.set(note.id, note);
        return send(res, 201, note);
      }
      return send(res, 405, { error: "Không hỗ trợ" });
    }

    const note = notes.get(id);
    if (!note) return send(res, 404, { error: "Không tìm thấy" });
    if (req.method === "GET") return send(res, 200, note);
    if (req.method === "PUT") {
      const body = await readJson(req);
      if (!hasText(body.text)) return send(res, 400, { error: "Thiếu text" });
      note.text = body.text.trim();
      return send(res, 200, note);
    }
    if (req.method === "DELETE") {
      notes.delete(id);
      return send(res, 204);
    }
    return send(res, 405, { error: "Không hỗ trợ" });
  }

  const tasks = new Map();
  let nextTaskId = 1;

  async function handleTasks(req, res, id) {
    const task = tasks.get(id);
    if (id !== undefined && !task) return send(res, 404, { error: "Không tìm thấy" });
    if (req.method === "GET") return send(res, 200, task ?? [...tasks.values()]);
    if (req.method === "DELETE" && task) {
      tasks.delete(id);
      return send(res, 204);
    }
    if (req.method !== (task ? "PUT" : "POST")) return send(res, 405, { error: "Không hỗ trợ" });

    const { title = task?.title, done = task?.done ?? false } = await readJson(req);
    if (!hasText(title)) return send(res, 400, { error: "Thiếu title" });
    if (typeof done !== "boolean") return send(res, 400, { error: "done không hợp lệ" });
    const saved = { id: task?.id ?? nextTaskId++, title: title.trim(), done };
    tasks.set(saved.id, saved);
    return send(res, task ? 200 : 201, saved);
  }

  return http.createServer(async (req, res) => {
    const [, resource, id] = new URL(req.url, "http://localhost").pathname.split("/");
    if (resource === "notes") return handleNotes(req, res, id === undefined ? undefined : Number(id));
    if (resource === "tasks") return handleTasks(req, res, id === undefined ? undefined : Number(id));
    return send(res, 404, { error: "Không tìm thấy" });
  });
}
