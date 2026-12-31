// Thanh tên app ở đầu mọi màn hình, và khung của màn hình đăng nhập, đăng ký.
import Constants from "expo-constants";
import type { ReactNode } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Screen } from "./ui";
import { color, maxWidth, radius, space } from "./ui/theme";

export const appName = Constants.expoConfig?.name;

export function AppBar({ children }: { children: ReactNode }) {
  return <View style={styles.bar}><View style={styles.content}>{children}</View></View>;
}

export function AuthScreen({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.page}>
      <AppBar><Text style={[styles.name, styles.alone]} numberOfLines={1}>{appName}</Text></AppBar>
      <Screen title={title} narrow><View style={styles.card}>{children}</View></Screen>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: color.page },
  bar: { backgroundColor: color.surface, borderBottomWidth: 1, borderBottomColor: color.line },
  content: { width: "100%", maxWidth, alignSelf: "center", flexDirection: "row", alignItems: "center", gap: space.md, paddingHorizontal: space.md },
  name: { fontSize: 17, fontWeight: "700", color: color.accent },
  alone: { lineHeight: 52 },
  card: { padding: space.md, borderWidth: 1, borderColor: color.line, borderRadius: radius, backgroundColor: color.surface },
});
