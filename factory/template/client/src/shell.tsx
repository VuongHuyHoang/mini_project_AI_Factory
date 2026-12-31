// Thanh tên app ở đầu mọi màn hình, và khung hiện đại của màn hình đăng nhập, đăng ký.
import Constants from "expo-constants";
import type { ReactNode } from "react";
import { Pressable, StyleSheet, Text, View, type PressableStateCallbackType } from "react-native";
import { Icon, PlaceProvider, Screen } from "./ui";
import { cardShadow, fontFamily, space, useTheme } from "./ui/theme";

export const appName = Constants.expoConfig?.name || "AI App";
const hovered = (s: PressableStateCallbackType) => (s as { hovered?: boolean }).hovered === true;

export function AppBar({ children }: { children: ReactNode }) {
  const { colors, preset } = useTheme();
  return (
    <View style={[styles.bar, { backgroundColor: colors.surface, borderBottomColor: colors.line }]}>
      <View style={[styles.content, { maxWidth: Math.max(preset.maxWidth, 1040) }]}>{children}</View>
    </View>
  );
}

export function ThemeToggle() {
  const { colors, mode, toggleMode } = useTheme();
  return (
    <Pressable
      testID="theme-toggle"
      accessibilityRole="button"
      accessibilityLabel={mode === "dark" ? "Chuyển sang nền sáng" : "Chuyển sang nền tối"}
      onPress={toggleMode}
      style={(s) => [styles.iconBtn, { borderColor: colors.line }, hovered(s) && { backgroundColor: colors.accentSoft, borderColor: colors.accent }]}
    >
      <Icon name={mode === "dark" ? "sun" : "moon"} size={17} color={colors.text} />
    </Pressable>
  );
}

export function AuthScreen({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  const { colors, mode, preset } = useTheme();
  return (
    <View style={[styles.page, { backgroundColor: colors.page }]}>
      <AppBar>
        <View style={styles.brandRow}>
          <View style={[styles.brandBadge, { backgroundColor: colors.accent }]}>
            <Icon name="sparkles" size={16} color={colors.onAccent} />
          </View>
          <Text style={[styles.name, { color: colors.text }]} numberOfLines={1}>{appName}</Text>
        </View>
        <ThemeToggle />
      </AppBar>
      <Screen title="" narrow>
        <View style={[
          styles.authCard,
          cardShadow(mode),
          {
            backgroundColor: colors.surface,
            borderColor: colors.line,
            borderWidth: preset.borderWidth,
            borderRadius: preset.cardRadius,
          },
        ]}>
          <View style={[styles.accentStrip, { backgroundColor: colors.accent }]} />
          <View style={styles.authBody}>
            <View style={styles.authHead}>
              <Text accessibilityRole="header" style={[styles.authTitle, { color: colors.text }]}>{title}</Text>
              {!!subtitle && <Text style={[styles.authSub, { color: colors.muted }]}>{subtitle}</Text>}
            </View>
            <PlaceProvider value="auth">{children}</PlaceProvider>
          </View>
        </View>
      </Screen>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1 },
  bar: { borderBottomWidth: 1 },
  content: {
    width: "100%",
    alignSelf: "center",
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: space.md,
    paddingHorizontal: space.md,
    minHeight: 58,
  },
  brandRow: { flexDirection: "row", alignItems: "center", gap: 10, flex: 1, minWidth: 0 },
  brandBadge: { width: 32, height: 32, borderRadius: 9, alignItems: "center", justifyContent: "center", flexShrink: 0 },
  name: { fontSize: 17, fontWeight: "700", fontFamily },
  iconBtn: { width: 36, height: 36, borderRadius: 10, borderWidth: 1, alignItems: "center", justifyContent: "center" },
  authCard: { overflow: "hidden" },
  accentStrip: { height: 4, width: "100%" },
  authBody: { padding: space.lg, gap: space.md },
  authHead: { gap: 4 },
  authTitle: { fontSize: 24, lineHeight: 32, fontWeight: "800", letterSpacing: -0.2, fontFamily },
  authSub: { fontSize: 14.5, lineHeight: 21, fontFamily },
});
