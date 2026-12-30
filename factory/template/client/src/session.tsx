// Phiên đăng nhập dùng chung cho cả app.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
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

  const forget = useCallback(async () => {
    setToken(null);
    setUser(null);
    await clearToken();
  }, []);

  const restore = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const saved = await readToken();
      setToken(saved);
      if (saved) setUser((await request<{ user: User }>("GET", "/api/auth/me")).user);
    } catch (problem) {
      // Lỗi 401 đã được onExpired xử lý. Lỗi khác thì giữ phiên để thử lại.
      if (!(problem instanceof ApiError && problem.status === 401)) {
        setError(problem instanceof Error ? problem.message : "Có lỗi xảy ra");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setOnExpired(() => void forget());
    void restore();
  }, [forget, restore]);

  async function start(path: string, body: unknown) {
    const session = await request<{ token: string; user: User }>("POST", path, body);
    await saveToken(session.token);
    setToken(session.token);
    setUser(session.user);
  }

  async function signOut() {
    // Mất mạng vẫn đăng xuất được trên máy này.
    await request("POST", "/api/auth/logout").catch(() => {});
    await forget();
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
