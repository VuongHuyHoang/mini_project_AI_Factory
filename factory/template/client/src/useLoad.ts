import { useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { request } from "./api";

/** Tải dữ liệu mỗi khi màn hình được mở hoặc quay lại. */
export function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setData(await request<T>("GET", path));
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Có lỗi xảy ra");
    }
  }, [path]);

  useFocusEffect(useCallback(() => void load(), [load]));
  return { data, error, reload: load };
}
