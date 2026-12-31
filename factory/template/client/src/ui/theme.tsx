import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Platform, type ViewStyle } from "react-native";
import { darkPalette, palette, stylePreset } from "./palette";

export type ThemeMode = "light" | "dark";

export type ThemeColors = {
  page: string;
  surface: string;
  surfaceAlt: string;
  line: string;
  text: string;
  muted: string;
  accent: string;
  accentSoft: string;
  onAccent: string;
  ok: string;
  okSoft: string;
  warn: string;
  warnSoft: string;
  danger: string;
  dangerSoft: string;
};

export const LIGHT_COLORS: ThemeColors = {
  ...palette,
  surface: "#FFFFFF",
  surfaceAlt: "#F7F8FA",
  onAccent: "#FFFFFF",
  ok: "#15803D",
  okSoft: "#DCFCE7",
  warn: "#B45309",
  warnSoft: "#FEF3C7",
  danger: "#B3261E",
  dangerSoft: "#FBEAE8",
};

export const DARK_COLORS: ThemeColors = {
  ...darkPalette,
  surfaceAlt: "#1D2430",
  onAccent: "#0A1014",
  ok: "#4ADE80",
  okSoft: "#113322",
  warn: "#FBBF24",
  warnSoft: "#3B280A",
  danger: "#FB7185",
  dangerSoft: "#3F1420",
};

export const color = LIGHT_COLORS;
export const space = { xs: 4, sm: 8, md: 16, lg: 24, xl: 36 };
export const radius = stylePreset.radius;
export const cardRadius = stylePreset.cardRadius;
export const maxWidth = stylePreset.maxWidth;
/** Từ bề ngang này trở lên thì nút không kéo dài hết màn hình. */
export const wide = 600;
/** Từ bề ngang này trở lên thì hiện thanh điều hướng trên đầu và hỗ trợ bố cục 2 cột. */
export const desktop = 860;

export const fontFamily = Platform.select({
  web: '"Be Vietnam Pro", "Inter", "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, sans-serif',
  default: undefined,
});

export function cardShadow(mode: ThemeMode): ViewStyle {
  if (!stylePreset.shadow) return {};
  if (Platform.OS === "web") {
    return {
      boxShadow: mode === "dark"
        ? "0 4px 18px rgba(0, 0, 0, 0.35), 0 1px 3px rgba(0, 0, 0, 0.25)"
        : "0 2px 10px rgba(15, 23, 42, 0.05), 0 1px 2px rgba(15, 23, 42, 0.04)",
    } as ViewStyle;
  }
  return {
    elevation: mode === "dark" ? 4 : 2,
    shadowColor: "#000000",
    shadowOpacity: mode === "dark" ? 0.3 : 0.07,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
  };
}

export type StylePreset = typeof stylePreset;

type ThemeValue = {
  mode: ThemeMode;
  colors: ThemeColors;
  preset: StylePreset;
  toggleMode: () => void;
};

const ThemeContext = createContext<ThemeValue>({
  mode: "light",
  colors: LIGHT_COLORS,
  preset: stylePreset,
  toggleMode: () => {},
});

const STORAGE_KEY = "app-theme-mode";

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<ThemeMode>("light");

  useEffect(() => {
    if (Platform.OS !== "web") return;
    try {
      const saved = globalThis.localStorage?.getItem(STORAGE_KEY);
      if (saved === "dark" || saved === "light") setMode(saved);
    } catch {
      // Bỏ qua nếu trình duyệt không cho đọc storage.
    }
  }, []);

  const toggleMode = useCallback(() => {
    setMode((prev) => {
      const next: ThemeMode = prev === "light" ? "dark" : "light";
      if (Platform.OS === "web") {
        try { globalThis.localStorage?.setItem(STORAGE_KEY, next); } catch { /* ignore */ }
      }
      return next;
    });
  }, []);

  const value = useMemo<ThemeValue>(() => ({
    mode,
    colors: mode === "dark" ? DARK_COLORS : LIGHT_COLORS,
    preset: stylePreset,
    toggleMode,
  }), [mode, toggleMode]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  return useContext(ThemeContext);
}
