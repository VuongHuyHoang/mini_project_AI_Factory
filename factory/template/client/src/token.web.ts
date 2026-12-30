// SecureStore không hỗ trợ web nên bản web lưu token trong localStorage.
const KEY = "token";

export const readToken = async () => localStorage.getItem(KEY);
export const saveToken = async (token: string) => localStorage.setItem(KEY, token);
export const clearToken = async () => localStorage.removeItem(KEY);
