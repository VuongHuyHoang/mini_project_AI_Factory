// Mọi màn hình trong thư mục (app) đều cần đăng nhập.
import Constants from "expo-constants";
import { Redirect, router, Stack } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSession } from "../../src/session";
import { color, maxWidth, space } from "../../src/ui/theme";

export default function AppLayout() {
  const { user, signOut } = useSession();
  if (!user) return <Redirect href="/login" />;
  return (
    <View style={styles.page}>
      <View style={styles.bar}>
        <View style={styles.barContent}>
          <Pressable testID="go-home" accessibilityRole="link" style={styles.link} onPress={() => router.dismissTo("/")}>
            <Text style={styles.name} numberOfLines={1}>{Constants.expoConfig?.name}</Text>
          </Pressable>
          <Pressable testID="sign-out" accessibilityRole="button" style={styles.link} onPress={signOut}>
            <Text style={styles.signOut}>Đăng xuất</Text>
          </Pressable>
        </View>
      </View>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: color.page } }} />
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: color.page },
  bar: { backgroundColor: color.surface, borderBottomWidth: 1, borderBottomColor: color.line },
  barContent: { width: "100%", maxWidth, alignSelf: "center", flexDirection: "row", justifyContent: "space-between", gap: space.md, paddingHorizontal: space.md },
  link: { minHeight: 52, justifyContent: "center", flexShrink: 1 },
  name: { fontSize: 17, fontWeight: "700", color: color.accent },
  signOut: { fontSize: 15, color: color.muted },
});
