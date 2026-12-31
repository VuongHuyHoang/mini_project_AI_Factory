// Thêm góp ý khi id là "new", ngược lại là sửa, hoặc chỉ đọc nếu là của người khác.
import { useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { request } from "../../../src/api";
import { Parts } from "../../../src/parts";
import { useSession } from "../../../src/session";
import { Button, ChoiceField, DeleteButton, ErrorText, Field, Form, Loading, ReadOnly, Screen } from "../../../src/ui";
import { useLeave } from "../../../src/useLeave";
import { useLoad } from "../../../src/useLoad";
import { CATEGORIES, categoryLabel, type Post } from "./index";

export default function PostScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const isNew = id === "new";
  return (
    <Screen title={isNew ? "Thêm góp ý" : "Góp ý"} back={{ href: "/posts", title: "Góp ý" }}>
      {isNew ? <PostForm /> : <ExistingPost id={id} />}
    </Screen>
  );
}

function ExistingPost({ id }: { id: string }) {
  const { user } = useSession();
  const { data: post, error, reload } = useLoad<Post>(`/api/posts/${id}`);
  if (!post) return <Loading error={error} onRetry={reload} />;
  const canEdit = post.ownerId === user?.id || user?.role === "admin";
  return (
    <>
      {canEdit ? <PostForm post={post} /> : (
        <ReadOnly
          rows={[
            { label: "Người viết", value: post.ownerName, testID: "posts-view-ownerName" },
            { label: "Tiêu đề", value: post.title, testID: "posts-view-title" },
            { label: "Nội dung", value: post.content, testID: "posts-view-content" },
            { label: "Nhóm", value: categoryLabel(post.category), testID: "posts-view-category" },
          ]}
        />
      )}
      <Parts of="posts" id={post.id} />
    </>
  );
}

function PostForm({ post }: { post?: Post }) {
  const [title, setTitle] = useState(post?.title ?? "");
  const [content, setContent] = useState(post?.content ?? "");
  const [category, setCategory] = useState<string | null>(post?.category ?? null);
  const [error, setError] = useState<string | null>(null);
  const leave = useLeave("/posts");

  /** Gửi lên API rồi về danh sách. Lỗi thì ở lại và giữ nội dung đang viết. */
  async function send(method: "POST" | "PUT" | "DELETE", data?: unknown) {
    setError(null);
    try {
      await request(method, post ? `/api/posts/${post.id}` : "/api/posts", data);
      leave();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <Form>
      <Field label="Tiêu đề" testID="posts-title" value={title} onChangeText={setTitle} maxLength={200} />
      <Field label="Nội dung" testID="posts-content" value={content} onChangeText={setContent} maxLength={5000} multiline />
      <ChoiceField label="Nhóm" testID="posts-category" value={category} onChange={setCategory} choices={CATEGORIES} />
      <ErrorText message={error} />
      <Button title="Lưu" testID="posts-save" onPress={() => send(post ? "PUT" : "POST", { title, content, category })} />
      {post && <DeleteButton title="Xóa góp ý" testID="posts-delete" onConfirm={() => send("DELETE")} />}
    </Form>
  );
}
