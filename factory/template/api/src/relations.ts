// Chức năng nào gắn vào chức năng nào. Factory sinh file này từ đặc tả.
// visibility và adminManages là của chức năng cha.
export const RELATIONS: Record<string, { parent: string; kind: "child" | "toggle"; visibility: "private" | "shared"; adminManages: boolean }> = {
};
