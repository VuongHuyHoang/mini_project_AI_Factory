import { router, type Href } from "expo-router";
import { Pressable, StyleSheet, Text, useWindowDimensions, View, type PressableStateCallbackType } from "react-native";
import { NAV } from "../../src/nav";
import { useSession } from "../../src/session";
import { appName } from "../../src/shell";
import { Badge, EmptyText, Icon, pickFeatureIcon, Screen } from "../../src/ui";
import { cardShadow, fontFamily, space, useTheme, wide } from "../../src/ui/theme";

const hovered = (s: PressableStateCallbackType) => (s as { hovered?: boolean }).hovered === true;

export default function Home() {
  const { user } = useSession();
  const { colors, mode, preset } = useTheme();
  const twoCol = useWindowDimensions().width >= wide;

  return (
    <Screen title="" width="wide">
      <View testID="home" style={styles.wrap}>
        <View style={[
          styles.hero,
          cardShadow(mode),
          {
            backgroundColor: colors.surface,
            borderColor: colors.line,
            borderWidth: preset.borderWidth,
            borderRadius: preset.cardRadius,
            borderLeftWidth: 4,
            borderLeftColor: colors.accent,
          },
        ]}>
          <View style={styles.heroTop}>
            <Badge label={user?.role === "admin" ? "Quản trị viên" : "Thành viên"} tone="accent" />
            <Text style={[styles.heroMeta, { color: colors.muted }]}>{NAV.length} chức năng sẵn sàng</Text>
          </View>
          <Text accessibilityRole="header" style={[styles.heroTitle, { color: colors.text }]}>Chào {user?.name}</Text>
          <Text style={[styles.heroSub, { color: colors.muted }]}>
            Chọn một chức năng bên dưới để bắt đầu làm việc trên {appName}.
          </Text>
        </View>

        {NAV.length === 0 ? (
          <EmptyText testID="home-empty" message="Chưa có chức năng nào trong ứng dụng." />
        ) : (
          <View style={[styles.grid, twoCol && styles.gridTwo]}>
            {NAV.map((item) => {
              const iconName = pickFeatureIcon(`${item.href} ${item.title}`);
              return (
                <Pressable
                  key={item.href}
                  testID={item.testID}
                  accessibilityRole="link"
                  onPress={() => router.push(item.href as Href)}
                  style={(s) => [
                    styles.card,
                    twoCol && styles.cardHalf,
                    cardShadow(mode),
                    {
                      backgroundColor: colors.surface,
                      borderColor: hovered(s) ? colors.accent : colors.line,
                      borderWidth: preset.borderWidth,
                      borderRadius: preset.cardRadius,
                    },
                    s.pressed && { opacity: 0.85 },
                  ]}
                >
                  <View style={styles.cardTop}>
                    <View style={[styles.iconBox, { backgroundColor: colors.accentSoft }]}>
                      <Icon name={iconName} size={22} color={colors.accent} />
                    </View>
                    <Icon name="chevron" size={18} color={colors.muted} />
                  </View>
                  <View style={styles.cardText}>
                    <Text style={[styles.cardTitle, { color: colors.text }]} numberOfLines={2}>{item.title}</Text>
                    <Text style={[styles.cardDesc, { color: colors.muted }]} numberOfLines={2}>{item.description}</Text>
                  </View>
                </Pressable>
              );
            })}
          </View>
        )}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.lg },
  hero: { padding: space.lg, gap: 8 },
  heroTop: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.sm },
  heroMeta: { fontSize: 13, fontWeight: "600", fontFamily },
  heroTitle: { fontSize: 28, lineHeight: 36, fontWeight: "800", letterSpacing: -0.3, fontFamily },
  heroSub: { fontSize: 15, lineHeight: 22, fontFamily },
  grid: { gap: space.md },
  gridTwo: { flexDirection: "row", flexWrap: "wrap" },
  card: { padding: 20, gap: 14, width: "100%" },
  cardHalf: { width: "48.5%", flexGrow: 1, minWidth: 260 },
  cardTop: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  iconBox: { width: 44, height: 44, borderRadius: 12, alignItems: "center", justifyContent: "center" },
  cardText: { gap: 4 },
  cardTitle: { fontSize: 17.5, lineHeight: 24, fontWeight: "700", fontFamily },
  cardDesc: { fontSize: 14.5, lineHeight: 21, fontFamily },
});
