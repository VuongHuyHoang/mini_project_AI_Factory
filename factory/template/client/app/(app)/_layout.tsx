// Mọi màn hình trong thư mục (app) đều cần đăng nhập. Trên máy tính hiển thị thanh điều hướng nhanh các chức năng.
import { Redirect, router, Stack, usePathname, type Href } from "expo-router";
import { Pressable, StyleSheet, Text, useWindowDimensions, View, type PressableStateCallbackType } from "react-native";
import { NAV } from "../../src/nav";
import { useSession } from "../../src/session";
import { AppBar, appName, ThemeToggle } from "../../src/shell";
import { Avatar, Badge, Icon, pickFeatureIcon } from "../../src/ui";
import { desktop, fontFamily, space, useTheme } from "../../src/ui/theme";

const hovered = (s: PressableStateCallbackType) => (s as { hovered?: boolean }).hovered === true;

export default function AppLayout() {
  const { user, signOut } = useSession();
  const { colors } = useTheme();
  const pathname = usePathname();
  const isDesktop = useWindowDimensions().width >= desktop;

  if (!user) return <Redirect href="/login" />;

  return (
    <View style={[styles.page, { backgroundColor: colors.page }]}>
      <AppBar>
        <Pressable
          testID="go-home" accessibilityRole="link"
          style={styles.brand}
          onPress={() => router.dismissTo("/")}
        >
          <View style={[styles.brandBadge, { backgroundColor: colors.accent }]}>
            <Icon name="sparkles" size={15} color={colors.onAccent} />
          </View>
          <Text style={[styles.name, { color: colors.text }]} numberOfLines={1}>{appName}</Text>
        </Pressable>

        {isDesktop && NAV.length > 0 && (
          <View style={styles.topNav}>
            {NAV.slice(0, 6).map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <Pressable
                  key={item.href}
                  testID={`top-${item.testID}`}
                  accessibilityRole="link"
                  onPress={() => router.push(item.href as Href)}
                  style={(s) => [
                    styles.navPill,
                    active && { backgroundColor: colors.accentSoft },
                    !active && hovered(s) && { backgroundColor: colors.surfaceAlt },
                  ]}
                >
                  <Icon name={pickFeatureIcon(`${item.href} ${item.title}`)} size={15} color={active ? colors.accent : colors.muted} />
                  <Text style={[styles.navText, { color: active ? colors.accent : colors.text }, active && styles.navActive]} numberOfLines={1}>
                    {item.title}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        )}

        <View style={styles.right}>
          <View style={styles.userBox}>
            <Avatar name={user.name} size={30} />
            {isDesktop && <Text style={[styles.user, { color: colors.text }]} numberOfLines={1}>{user.name}</Text>}
            {user.role === "admin" && <Badge label="Admin" tone="accent" />}
          </View>
          <ThemeToggle />
          <Pressable
            testID="sign-out" accessibilityRole="button"
            style={(s) => [styles.signOutBtn, { borderColor: colors.line }, hovered(s) && { backgroundColor: colors.dangerSoft, borderColor: colors.danger }]}
            onPress={signOut}
          >
            <Icon name="logout" size={15} color={colors.text} />
            <Text style={[styles.signOut, { color: colors.text }]}>Đăng xuất</Text>
          </Pressable>
        </View>
      </AppBar>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.page } }} />
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1 },
  brand: { flexDirection: "row", alignItems: "center", gap: 9, flexShrink: 1, minWidth: 0, minHeight: 44 },
  brandBadge: { width: 30, height: 30, borderRadius: 9, alignItems: "center", justifyContent: "center", flexShrink: 0 },
  name: { fontSize: 16.5, fontWeight: "800", letterSpacing: -0.2, fontFamily },
  topNav: { flex: 1, flexDirection: "row", alignItems: "center", gap: 4, minWidth: 0, overflow: "hidden" },
  navPill: { flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: 11, minHeight: 36, borderRadius: 10 },
  navText: { fontSize: 14, fontWeight: "500", fontFamily },
  navActive: { fontWeight: "700" },
  right: { flexDirection: "row", alignItems: "center", gap: 8, flexShrink: 0 },
  userBox: { flexDirection: "row", alignItems: "center", gap: 8 },
  user: { maxWidth: 130, fontSize: 14, fontWeight: "600", fontFamily },
  signOutBtn: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 36, paddingHorizontal: 11, borderRadius: 10, borderWidth: 1 },
  signOut: { fontSize: 13.5, fontWeight: "600", fontFamily },
});
