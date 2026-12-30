import { Slot } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { SessionProvider, useSession } from "../src/session";
import { Loading, Screen } from "../src/ui";
import { color } from "../src/ui/theme";

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <SafeAreaView style={{ flex: 1, backgroundColor: color.surface }}>
        <SessionProvider>
          <Content />
        </SessionProvider>
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

function Content() {
  const { loading, error, retry } = useSession();
  if (loading || error) return <Screen title=""><Loading error={error} onRetry={retry} /></Screen>;
  return <Slot />;
}
