import { Image, Pressable, ScrollView, StyleSheet, View } from "react-native";
import {
  ArrowUpRight,
  ChevronRight,
  MapPinned,
  Route,
  Store,
  UserRound,
} from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { RootStackParamList } from "@/navigation/types";
import { env } from "@/lib/env";
import { useAuth } from "@/providers/AuthProvider";
import { Text } from "@/design/typography";

const ink = "#073f40";
export function WelcomeScreen() {
  const { continueAsGuest } = useAuth();
  const navigation =
    useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const insets = useSafeAreaInsets();
  const items = [
    {
      Icon: MapPinned,
      title: "Explore Bhatkal taluk",
      detail: "200 unverified listings · offline catalogue",
      go: () => navigation.navigate("CataloguePreview"),
    },
    {
      Icon: Route,
      title: "Research demo",
      detail: "Predict the next stop using simulated visits",
      go: () => navigation.navigate("Demo"),
    },
    ...(env.evaluator
      ? []
      : [
          {
            Icon: UserRound,
            title: "Customer sign in",
            detail: "Save places, book services and report issues",
            go: () => navigation.navigate("Auth"),
          },
          {
            Icon: Store,
            title: "Business sign in",
            detail: "Manage your listing and bookings",
            go: () => navigation.navigate("BusinessAuth"),
          },
        ]),
  ];
  return (
    <ScrollView
      style={s.page}
      contentContainerStyle={{ paddingBottom: insets.bottom + 20 }}
    >
      <View style={{ paddingTop: insets.top + 14, backgroundColor: "#91d5cf" }}>
        <View style={s.brand}>
          <Image
            style={s.mark}
            source={require("../../../assets/cityguide.png")}
          />
          <Text weight="semibold" style={{ color: ink, fontSize: 22 }}>
            CityGuide
          </Text>
        </View>
        <Image
          source={require("../../../assets/coast.png")}
          style={s.coast}
          resizeMode="cover"
        />
      </View>
      <View style={s.body}>
        <Text variant="display" weight="bold" style={s.title}>
          Where next in Bhatkal?
        </Text>
        {!env.evaluator && (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Continue as guest"
            onPress={continueAsGuest}
            style={({ pressed }) => [s.action, pressed && s.pressed]}
          >
            <Text weight="semibold" tone="inverse">
              Explore as a guest
            </Text>
            <ArrowUpRight color="#ffdf98" size={22} />
          </Pressable>
        )}
        {items.map(({ Icon, title, detail, go }) => (
          <Pressable
            key={title}
            accessibilityRole="button"
            onPress={go}
            style={({ pressed }) => [s.row, pressed && s.pressed]}
          >
            <Icon color={ink} size={23} strokeWidth={1.8} />
            <View style={{ flex: 1, gap: 3 }}>
              <Text weight="semibold" style={{ color: ink }}>
                {title}
              </Text>
              <Text style={s.detail}>{detail}</Text>
            </View>
            <ChevronRight size={18} color={ink} />
          </Pressable>
        ))}
      </View>
    </ScrollView>
  );
}
const s = StyleSheet.create({
  page: { flex: 1, backgroundColor: "#fff8e9" },
  brand: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingHorizontal: 22,
  },
  mark: { width: 35, height: 35, borderRadius: 11 },
  coast: { width: "100%", aspectRatio: 1.57, maxHeight: 330 },
  body: { paddingHorizontal: 22, paddingTop: 20 },
  title: { color: ink, fontSize: 33, lineHeight: 39, marginBottom: 16 },
  action: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 20,
    paddingVertical: 16,
    backgroundColor: ink,
    borderRadius: 16,
    marginBottom: 6,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    gap: 14,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderColor: "#dedaca",
  },
  detail: { fontSize: 13, lineHeight: 18, color: "#526760" },
  pressed: { opacity: 0.65 },
});
