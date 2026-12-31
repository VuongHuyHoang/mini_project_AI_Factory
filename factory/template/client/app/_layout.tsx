import { Slot } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { SessionProvider, useSession } from "../src/session";
import { Loading, Screen, ThemeProvider, useTheme } from "../src/ui";

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <ThemedRoot />
      </ThemeProvider>
    </SafeAreaProvider>
  );
}

function ThemedRoot() {
  const { colors, mode } = useTheme();
  return (
    <>
      <StatusBar style={mode === "dark" ? "light" : "dark"} />
      <SafeAreaView style={{ flex: 1, backgroundColor: colors.surface }}>
        <SessionProvider>
          <Content />
        </SessionProvider>
      </SafeAreaView>
    </>
  );
}

function Content() {
  const { loading, error, retry } = useSession();
  if (loading || error) return <Screen title=""><Loading error={error} onRetry={retry} /></Screen>;
  return <Slot />;
}
