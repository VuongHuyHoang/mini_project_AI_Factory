import { View } from "react-native";
import { NAV } from "../../src/nav";
import { useSession } from "../../src/session";
import { List, ListItem, Screen } from "../../src/ui";

export default function Home() {
  const { user } = useSession();
  return (
    <Screen title={`Chào ${user?.name}`}>
      <View testID="home">
        <List>
          {NAV.map((item) => (
            <ListItem key={item.href} href={item.href} title={item.title} detail={item.description} testID={item.testID} />
          ))}
        </List>
      </View>
    </Screen>
  );
}
