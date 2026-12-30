// Lưu token trên Android trong kho khóa của máy. Bản web dùng token.web.ts.
import * as SecureStore from "expo-secure-store";

const KEY = "token";

export const readToken = () => SecureStore.getItemAsync(KEY);
export const saveToken = (token: string) => SecureStore.setItemAsync(KEY, token);
export const clearToken = () => SecureStore.deleteItemAsync(KEY);
