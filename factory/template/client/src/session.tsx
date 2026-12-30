// Phiên đăng nhập dùng chung cho cả app.
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { ApiError, request, setOnExpired, setToken } from "./api";
import { clearToken, readToken, saveToken } from "./token";

export type User = { id: number; email: string; name: string; role: "admin" | "member" };

type Session = {
  user: User | null;
  /** Đang kiểm tra phiên đã lưu. */
  loading: boolean;
  /** Lỗi khi kiểm tra phiên đã lưu, ví dụ mất mạng. */
  error: string | null;
  retry: () => Promise<void>;
  signIn: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
};

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession phải nằm trong SessionProvider");
  return session;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const current = useRef<string | null>(null);

  const use = useCallback((token: string | null) => {
    current.current = token;
    setToken(token);
  }, []);

  /** Quên phiên này trên máy. Chỉ xóa token đã lưu nếu đúng là nó, vì tab khác có thể đã đăng nhập lại. */
  const forget = useCallback(async (token: string) => {
    use(null);
    setUser(null);
    if ((await readToken()) === token) await clearToken();
  }, [use]);

  const restore = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const saved = await readToken();
      use(saved);
      if (saved) setUser((await request<{ user: User }>("GET", "/api/auth/me")).user);
    } catch (problem) {
      // Lỗi 401 đã được onExpired xử lý. Lỗi khác thì giữ phiên để thử lại.
      if (!(problem instanceof ApiError && problem.status === 401)) {
        setError(problem instanceof Error ? problem.message : "Có lỗi xảy ra");
      }
    } finally {
      setLoading(false);
    }
  }, [use]);

  useEffect(() => {
    setOnExpired((expired) => void forget(expired));
    void restore();
  }, [forget, restore]);

  async function start(path: string, body: unknown) {
    const session = await request<{ token: string; user: User }>("POST", path, body);
    await saveToken(session.token);
    use(session.token);
    setUser(session.user);
  }

  async function signOut() {
    const token = current.current;
    if (!token) return;
    // Không chờ server: mất mạng vẫn đăng xuất được, và câu trả lời muộn không ảnh hưởng người đăng nhập sau.
    request("POST", "/api/auth/logout").catch(() => {});
    await forget(token);
  }

  return (
    <SessionContext.Provider
      value={{
        user,
        loading,
        error,
        retry: restore,
        signIn: (email, password) => start("/api/auth/login", { email, password }),
        register: (name, email, password) => start("/api/auth/register", { name, email, password }),
        signOut,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}
