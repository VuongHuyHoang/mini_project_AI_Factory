import { router } from "expo-router";
import { useState } from "react";
import { Button, ChoiceField, EmptyText, List, ListItem, Loading, Screen, showTime } from "../../../src/ui";
import { useLoad } from "../../../src/useLoad";

export type Post = { id: number; title: string; content: string; category: string; createdAt: string; ownerId: number; ownerName: string };

export const CATEGORIES = [
  { value: "moi-truong", label: "Môi trường làm việc" },
  { value: "quy-trinh", label: "Quy trình" },
  { value: "phuc-loi", label: "Phúc lợi" },
];
export const categoryLabel = (value: string) => CATEGORIES.find((c) => c.value === value)?.label ?? value;

export default function Posts() {
  const [category, setCategory] = useState("all");
  const { data: posts, error, reload } = useLoad<Post[]>(category === "all" ? "/api/posts" : `/api/posts?category=${category}`);
  return (
    <Screen title="Góp ý" back={{ href: "/", title: "Trang chính" }}>
      <Button title="Thêm góp ý" testID="posts-add" onPress={() => router.push("/posts/new")} />
      <ChoiceField
        label="Nhóm" testID="posts-filter-category" value={category} onChange={(value) => setCategory(value ?? "all")}
        choices={[{ value: "all", label: "Tất cả" }, ...CATEGORIES]}
      />
      {(!posts || error) && <Loading error={error} onRetry={reload} />}
      {posts?.length === 0 && (category === "all"
        ? <EmptyText testID="posts-empty" message="Chưa có góp ý nào. Hãy viết góp ý đầu tiên." />
        : <EmptyText testID="posts-no-match" message="Chưa có góp ý nào thuộc nhóm này." />)}
      {!!posts?.length && (
        <List>
          {posts.map((post) => (
            <ListItem
              key={post.id} href={`/posts/${post.id}`} testID={`posts-item-${post.id}`}
              title={post.title} detail={`${categoryLabel(post.category)} · ${post.ownerName}`} meta={showTime(post.createdAt)}
            />
          ))}
        </List>
      )}
    </Screen>
  );
}
