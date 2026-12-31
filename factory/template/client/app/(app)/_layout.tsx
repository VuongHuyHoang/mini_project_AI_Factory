// Mọi màn hình trong thư mục (app) đều cần đăng nhập.
import { Redirect, router, Stack } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSession } from "../../src/session";
import { AppBar, appName } from "../../src/shell";
import { color } from "../../src/ui/theme";

export default function AppLayout() {
  const { user, signOut } = useSession();
  if (!user) return <Redirect href="/login" />;
  return (
    <View style={styles.page}>
      <AppBar>
        <Pressable testID="go-home" accessibilityRole="link" style={[styles.link, styles.home]} onPress={() => router.dismissTo("/")}>
          <Text style={styles.name} numberOfLines={1}>{appName}</Text>
        </Pressable>
        <Text style={styles.user} numberOfLines={1}>{user.name}</Text>
        <Pressable testID="sign-out" accessibilityRole="button" style={styles.link} onPress={signOut}>
          <Text style={styles.signOut}>Đăng xuất</Text>
        </Pressable>
      </AppBar>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: color.page } }} />
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: color.page },
  link: { minHeight: 52, justifyContent: "center" },
  home: { flex: 1, minWidth: 0 },
  name: { fontSize: 17, fontWeight: "700", color: color.accent },
  user: { flexShrink: 1, fontSize: 15, color: color.muted },
  signOut: { fontSize: 15, fontWeight: "600", color: color.text },
});
