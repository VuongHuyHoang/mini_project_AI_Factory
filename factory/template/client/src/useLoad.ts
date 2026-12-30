import { useFocusEffect } from "expo-router";
import { useCallback, useRef, useState } from "react";
import { request } from "./api";

/** Tải dữ liệu mỗi khi màn hình được mở, quay lại, hoặc khi path đổi. */
export function useLoad<T>(path: string) {
  const latest = useRef(0);
  const [result, setResult] = useState<{ path: string; data: T | null; error: string | null }>({ path, data: null, error: null });

  const load = useCallback(async () => {
    const id = ++latest.current;
    // Câu trả lời của lần tải cũ có thể về sau, khi đó phải bỏ qua.
    const update = (data: T | null, error: string | null) => {
      if (id === latest.current) setResult((old) => ({ path, data: data ?? (old.path === path ? old.data : null), error }));
    };
    update(null, null);
    try {
      update(await request<T>("GET", path), null);
    } catch (problem) {
      update(null, problem instanceof Error ? problem.message : "Có lỗi xảy ra");
    }
  }, [path]);

  useFocusEffect(useCallback(() => void load(), [load]));
  // Khi path vừa đổi, không hiện dữ liệu của path cũ.
  const { data, error } = result.path === path ? result : { data: null, error: null };
  return { data, error, reload: load };
}
