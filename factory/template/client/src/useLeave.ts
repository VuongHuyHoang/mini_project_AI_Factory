import { router, useFocusEffect, type Href } from "expo-router";
import { useCallback, useRef } from "react";

/** Hàm rời màn hình sau khi lưu xong. Không làm gì nếu người dùng đã tự sang màn hình khác. */
export function useLeave(href: string) {
  const focused = useRef(false);
  useFocusEffect(useCallback(() => {
    focused.current = true;
    return () => void (focused.current = false);
  }, []));
  return useCallback(() => {
    if (focused.current) router.dismissTo(href as Href);
  }, [href]);
}
