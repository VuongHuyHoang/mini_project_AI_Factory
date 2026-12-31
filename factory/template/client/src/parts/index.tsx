// Phần của các chức năng con hiện trong màn hình của mục cha. Factory sinh file này từ đặc tả.
import type { ComponentType } from "react";
import { View } from "react-native";
import { space } from "../ui/theme";

const PARTS: Record<string, ComponentType<{ parentId: number }>[]> = {
};

/** Đặt dưới nội dung của một mục đã có. Chưa có chức năng con nào thì là một phần tử trống có testID "<of>-parts". */
export function Parts({ of, id }: { of: string; id: number }) {
  return <View testID={`${of}-parts`} style={{ gap: space.md }}>{PARTS[of]?.map((Part, i) => <Part key={`${i}-${id}`} parentId={id} />)}</View>;
}
