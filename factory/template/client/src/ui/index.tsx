// Bộ thành phần giao diện dùng chung: hỗ trợ Sáng/Tối, icon Lucide, thẻ nổi, badge ngữ nghĩa, bố cục 2 cột và biểu đồ SVG.
import { router, type Href } from "expo-router";
import { Children, createContext, isValidElement, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import {
  Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, useWindowDimensions, View,
  type PressableStateCallbackType, type TextInputProps,
} from "react-native";
import { plainText, showTime } from "./format";
import { EmptyIllustration, Icon, type IconName } from "./icons";
import { cardShadow, desktop, fontFamily, space, useTheme, wide, type ThemeColors } from "./theme";

export { readDate, readInteger, readOptional, showDate, showInteger, showTime } from "./format";
export { Icon, pickFeatureIcon, type IconName } from "./icons";
export { ThemeProvider, useTheme } from "./theme";

/** Nơi đặt thành phần. Trong Section, Auth và Entry thì không bọc thêm Card trùng lặp và thu gọn kích thước nút. */
const Place = createContext<"page" | "narrow" | "auth" | "section" | "entry">("page");

export function PlaceProvider({ value, children }: { value: "page" | "narrow" | "auth" | "section" | "entry"; children: ReactNode }) {
  return <Place.Provider value={value}>{children}</Place.Provider>;
}

const hovered = (state: PressableStateCallbackType) => (state as { hovered?: boolean }).hovered === true;

export type Tone = "accent" | "ok" | "warn" | "danger" | "neutral";

function toneColors(colors: ThemeColors, tone: Tone) {
  return {
    accent: { bg: colors.accentSoft, fg: colors.accent },
    ok: { bg: colors.okSoft, fg: colors.ok },
    warn: { bg: colors.warnSoft, fg: colors.warn },
    danger: { bg: colors.dangerSoft, fg: colors.danger },
    neutral: { bg: colors.surfaceAlt, fg: colors.muted },
  }[tone];
}

const AVATAR_TONES = [
  ["#E0F2FE", "#0369A1"],
  ["#DCFCE7", "#15803D"],
  ["#FEF3C7", "#B45309"],
  ["#F3E8FF", "#7E22CE"],
  ["#FFE4E6", "#BE123C"],
  ["#E0E7FF", "#4338CA"],
];

function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (!words.length) return "?";
  if (words.length === 1) return words[0]!.slice(0, 2).toUpperCase();
  return `${words[0]![0]}${words[words.length - 1]![0]}`.toUpperCase();
}

/** Avatar tròn chữ cái đầu, màu ổn định theo tên người dùng. */
export function Avatar({ name, size = 34 }: { name: string; size?: number }) {
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) >>> 0;
  const [bg, fg] = AVATAR_TONES[hash % AVATAR_TONES.length]!;
  return (
    <View style={[styles.avatar, { width: size, height: size, borderRadius: size / 2, backgroundColor: bg }]}>
      <Text style={[styles.avatarText, { fontSize: Math.max(11, Math.round(size * 0.38)), color: fg }]}>{initials(name)}</Text>
    </View>
  );
}

export type BadgeItem = { label: string; tone?: Tone };

/** Nhãn màu ngữ nghĩa cho trạng thái, danh mục, mức ưu tiên. */
export function Badge({ label, tone = "neutral" }: BadgeItem) {
  const { colors } = useTheme();
  const t = toneColors(colors, tone);
  return (
    <View style={[styles.badge, { backgroundColor: t.bg }]}>
      <Text style={[styles.badgeText, { color: t.fg }]} numberOfLines={1}>{label}</Text>
    </View>
  );
}

/** Thẻ nền nổi có tiêu đề tùy chọn, dùng cho dashboard hoặc khu vực phức tạp. */
export function Card({ title, subtitle, action, children }: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  const { colors, mode, preset } = useTheme();
  const pad = preset.density === "compact" ? 14 : 20;
  return (
    <View style={[
      styles.card,
      cardShadow(mode),
      { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.cardRadius, padding: pad },
    ]}>
      {(title || action) && (
        <View style={styles.cardHead}>
          <View style={styles.flex1}>
            {!!title && <Text style={[styles.cardTitle, { color: colors.text }]}>{title}</Text>}
            {!!subtitle && <Text style={[styles.caption, { color: colors.muted }]}>{subtitle}</Text>}
          </View>
          {action}
        </View>
      )}
      {children}
    </View>
  );
}

/** Khung của một màn hình. Hỗ trợ nút hành động đặt ngay góc phải tiêu đề và chọn độ rộng. */
export function Screen({ title, subtitle, back, action, narrow = false, width = "normal", children }: {
  title: string;
  subtitle?: string;
  back?: { href: string; title: string };
  action?: ReactNode;
  /** Cột hẹp, dành cho màn hình đăng nhập. */
  narrow?: boolean;
  /** "wide" mở rộng thêm trên máy tính cho dashboard hoặc bố cục 2 cột. */
  width?: "normal" | "wide";
  children: ReactNode;
}) {
  const { colors, preset } = useTheme();
  const { width: winW } = useWindowDimensions();
  const isWide = winW >= wide;
  const maxW = narrow ? 440 : width === "wide" ? Math.max(preset.maxWidth, 1040) : preset.maxWidth;
  return (
    <ScrollView
      style={[styles.page, { backgroundColor: colors.page }]}
      contentContainerStyle={[styles.content, { maxWidth: maxW }, narrow && styles.narrow]}
      keyboardShouldPersistTaps="handled"
    >
      {back && (
        <Pressable
          testID="back" accessibilityRole="link"
          style={(s) => [styles.back, hovered(s) && { backgroundColor: colors.accentSoft }]}
          onPress={() => router.dismissTo(back.href as Href)}
        >
          <Text style={[styles.backText, { color: colors.accent }]}>‹ {back.title}</Text>
        </Pressable>
      )}
      {(!!title || !!action) && (
        <View style={[styles.screenHead, isWide && styles.screenHeadWide]}>
          <View style={styles.flex1}>
            {!!title && <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{title}</Text>}
            {!!subtitle && <Text style={[styles.subtitle, { color: colors.muted }]}>{subtitle}</Text>}
          </View>
          {action}
        </View>
      )}
      <Place.Provider value={narrow ? "narrow" : "page"}>{children}</Place.Provider>
    </ScrollView>
  );
}

/** Nút tự khóa đến khi onPress xong, tích hợp icon vector Lucide và hiệu ứng hover mượt. */
export function Button({ title, testID, onPress, kind = "primary", icon }: {
  title: string;
  testID: string;
  onPress: () => void | Promise<void>;
  kind?: "primary" | "secondary" | "danger";
  icon?: IconName;
}) {
  const running = useRef(false);
  const mounted = useRef(true);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    mounted.current = true;
    return () => void (mounted.current = false);
  }, []);

  async function press() {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      await onPress();
    } finally {
      running.current = false;
      if (mounted.current) setBusy(false);
    }
  }

  const { colors, preset } = useTheme();
  const place = useContext(Place);
  const small = place === "entry";
  const natural = useWindowDimensions().width >= wide && place !== "narrow" && place !== "auth";

  const boxStyle = kind === "primary"
    ? { backgroundColor: colors.accent, borderColor: colors.accent }
    : kind === "danger"
      ? { backgroundColor: colors.surface, borderColor: colors.line }
      : { backgroundColor: colors.surface, borderColor: colors.line };
  const hoverStyle = kind === "primary"
    ? { opacity: 0.92 }
    : kind === "danger"
      ? { borderColor: colors.danger, backgroundColor: colors.dangerSoft }
      : { borderColor: colors.accent, backgroundColor: colors.accentSoft };
  const textColor = kind === "primary" ? colors.onAccent : kind === "danger" ? colors.danger : colors.text;

  return (
    <Pressable
      testID={testID} accessibilityRole="button" accessibilityState={{ busy, disabled: busy }} onPress={press}
      style={(state) => [
        styles.button,
        { minHeight: small ? 36 : preset.controlHeight, borderRadius: preset.radius, borderWidth: preset.borderWidth },
        boxStyle,
        natural && styles.buttonNatural,
        small && styles.buttonSmall,
        hovered(state) && hoverStyle,
        (state.pressed || busy) && styles.dimmed,
      ]}
    >
      {icon && <Icon name={icon} size={small ? 15 : 17} color={textColor} />}
      <Text style={[styles.buttonText, small && styles.buttonTextSmall, { color: textColor }]}>{title}</Text>
    </Pressable>
  );
}

/** Xếp các nút hành động (Lưu, Xóa, Hủy) gọn trên cùng một hàng. */
export function ActionRow({ children }: { children: ReactNode }) {
  const { colors } = useTheme();
  return <View style={[styles.actionRow, { borderTopColor: colors.line }]}>{children}</View>;
}

/** Nút xóa, phải bấm xác nhận thêm một lần. Nút xác nhận có testID là "<testID>-confirm". */
export function DeleteButton({ title, testID, onConfirm }: {
  title: string;
  testID: string;
  onConfirm: () => Promise<void>;
}) {
  const [asking, setAsking] = useState(false);
  if (!asking) return <Button title={title} testID={testID} kind="danger" icon="trash" onPress={() => setAsking(true)} />;
  return (
    <View style={styles.row}>
      <Button title="Xóa hẳn" testID={`${testID}-confirm`} kind="danger" icon="trash" onPress={onConfirm} />
      <Button title="Giữ lại" testID={`${testID}-cancel`} kind="secondary" onPress={() => setAsking(false)} />
    </View>
  );
}

/** Ô nhập có nhãn và gợi ý tùy chọn. */
export function Field({ label, hint, multiline, style, ...input }: TextInputProps & { label: string; hint?: string; testID: string }) {
  const [focused, setFocused] = useState(false);
  const { colors, preset } = useTheme();
  const place = useContext(Place);
  const inPart = place === "section" || place === "entry";
  return (
    <View style={styles.field}>
      <Text style={[styles.label, { color: colors.text }]}>{label}</Text>
      <TextInput
        accessibilityLabel={label} multiline={multiline} placeholderTextColor={colors.muted}
        onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
        style={[
          styles.input,
          {
            minHeight: preset.controlHeight,
            borderRadius: preset.radius,
            borderWidth: preset.borderWidth,
            borderColor: focused ? colors.accent : colors.line,
            backgroundColor: colors.surface,
            color: colors.text,
          },
          multiline && styles.multiline,
          multiline && inPart && styles.multilineSmall,
          Platform.OS === "web" && focused && ({ boxShadow: `0 0 0 3px ${colors.accentSoft}` } as object),
          style,
        ]}
        {...input}
      />
      {!!hint && <Text style={[styles.meta, { color: colors.muted }]}>{hint}</Text>}
    </View>
  );
}

/** Nút bật tắt hiện đại. */
export function Toggle({ label, testID, value, onChange, on, off }: {
  label: string;
  testID: string;
  value: boolean;
  onChange: (value: boolean) => void;
  on: string;
  off: string;
}) {
  const { colors, preset } = useTheme();
  return (
    <View style={styles.field}>
      <Text style={[styles.label, { color: colors.text }]}>{label}</Text>
      <Pressable
        testID={testID} role="switch" aria-checked={value} aria-label={label} onPress={() => onChange(!value)}
        style={[
          styles.toggle,
          {
            minHeight: preset.controlHeight,
            borderRadius: preset.radius,
            borderWidth: preset.borderWidth,
            borderColor: value ? colors.accent : colors.line,
            backgroundColor: value ? colors.accentSoft : colors.surface,
          },
        ]}
      >
        <View style={[styles.track, { backgroundColor: value ? colors.accent : colors.line }, value && styles.trackOn]}>
          <View style={[styles.thumb, { backgroundColor: "#FFFFFF" }]} />
        </View>
        <Text style={[styles.toggleText, { color: value ? colors.accent : colors.text }, value && styles.bold]}>{value ? on : off}</Text>
      </Pressable>
    </View>
  );
}

export type Choice = { value: string; label: string };

/** Chọn một trong vài giá trị, cũng dùng làm bộ lọc. Mỗi lựa chọn có testID là "<testID>-<value>". */
export function ChoiceField({ label, testID, value, choices, onChange, clearable = false }: {
  label: string;
  testID: string;
  value: string | null;
  choices: Choice[];
  onChange: (value: string | null) => void;
  clearable?: boolean;
}) {
  const { colors, preset } = useTheme();
  return (
    <View style={styles.field} role="radiogroup" aria-label={label}>
      <Text style={[styles.label, { color: colors.text }]}>{label}</Text>
      <View style={styles.row}>
        {choices.map((choice) => {
          const chosen = choice.value === value;
          return (
            <Pressable
              key={choice.value} testID={`${testID}-${choice.value}`} role="radio" aria-checked={chosen}
              onPress={() => onChange(chosen && clearable ? null : choice.value)}
              style={(s) => [
                styles.choice,
                {
                  borderWidth: preset.borderWidth,
                  borderColor: chosen ? colors.accent : hovered(s) ? colors.muted : colors.line,
                  backgroundColor: chosen ? colors.accentSoft : colors.surface,
                },
              ]}
            >
              {chosen && <Icon name="check" size={14} color={colors.accent} strokeWidth={2.5} />}
              <Text style={[styles.choiceText, { color: chosen ? colors.accent : colors.text }, chosen && styles.bold]}>{choice.label}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

/** Gom các bộ lọc vào một thanh công cụ nền card gọn gàng. */
export function FilterBar({ children }: { children: ReactNode }) {
  const { colors, mode, preset } = useTheme();
  return (
    <View style={[
      styles.filterBar,
      cardShadow(mode),
      { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.cardRadius },
    ]}>
      {children}
    </View>
  );
}

/** Thanh thẻ số liệu nhanh (KPI) ở đầu danh sách hoặc dashboard. */
export function SummaryBar({ items }: { items: { label: string; value: string; hint?: string; tone?: Tone; icon?: IconName }[] }) {
  const { colors, mode, preset } = useTheme();
  return (
    <View style={styles.summaryGrid}>
      {items.map((item, i) => {
        const t = toneColors(colors, item.tone ?? "accent");
        return (
          <View
            key={i}
            style={[
              styles.summaryCard,
              cardShadow(mode),
              { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.cardRadius },
            ]}
          >
            <View style={styles.summaryTop}>
              <Text style={[styles.caption, { color: colors.muted }]} numberOfLines={1}>{item.label}</Text>
              {item.icon && (
                <View style={[styles.miniIcon, { backgroundColor: t.bg }]}>
                  <Icon name={item.icon} size={15} color={t.fg} />
                </View>
              )}
            </View>
            <Text style={[styles.summaryValue, { color: colors.text }]} numberOfLines={1}>{item.value}</Text>
            {!!item.hint && <Text style={[styles.meta, { color: colors.muted }]} numberOfLines={1}>{item.hint}</Text>}
          </View>
        );
      })}
    </View>
  );
}

/** Biểu đồ thanh ngang gọn cho app chi tiêu, thống kê, tiến độ. */
export function BarChart({ title, items }: { title?: string; items: { label: string; value: number; display?: string }[] }) {
  const { colors } = useTheme();
  const max = Math.max(1, ...items.map((x) => Math.max(0, x.value)));
  return (
    <Card title={title}>
      <View style={styles.chartList}>
        {items.map((item, i) => {
          const pct = Math.max(2, Math.round((Math.max(0, item.value) / max) * 100));
          return (
            <View key={i} style={styles.chartRow}>
              <View style={styles.chartHead}>
                <Text style={[styles.label, { color: colors.text }]} numberOfLines={1}>{item.label}</Text>
                <Text style={[styles.meta, { color: colors.muted }]}>{item.display ?? String(item.value)}</Text>
              </View>
              <View style={[styles.chartTrack, { backgroundColor: colors.surfaceAlt }]}>
                <View style={[styles.chartFill, { width: `${pct}%`, backgroundColor: colors.accent }]} />
              </View>
            </View>
          );
        })}
      </View>
    </Card>
  );
}

/** Bố cục 2 cột trên máy tính (>= 860px), tự xếp dọc trên điện thoại. */
export function SplitView({ main, aside }: { main: ReactNode; aside: ReactNode }) {
  const isDesktop = useWindowDimensions().width >= desktop;
  return (
    <View style={[styles.split, isDesktop && styles.splitDesktop]}>
      <View style={isDesktop ? styles.splitMain : styles.splitStack}>{main}</View>
      <View style={isDesktop ? styles.splitAside : styles.splitStack}>{aside}</View>
    </View>
  );
}

/** Thanh chuyển tab phân đoạn gọn gàng. */
export function Tabs({ items, value, onChange, testID }: {
  items: { value: string; label: string; badge?: string | number }[];
  value: string;
  onChange: (value: string) => void;
  testID?: string;
}) {
  const { colors, preset } = useTheme();
  return (
    <View
      role="tablist"
      style={[styles.tabs, { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.radius }]}
    >
      {items.map((item) => {
        const active = item.value === value;
        return (
          <Pressable
            key={item.value}
            testID={testID ? `${testID}-${item.value}` : undefined}
            role="tab"
            aria-selected={active}
            onPress={() => onChange(item.value)}
            style={[styles.tabBtn, { borderRadius: Math.max(6, preset.radius - 3), backgroundColor: active ? colors.accent : "transparent" }]}
          >
            <Text style={[styles.tabText, { color: active ? colors.onAccent : colors.muted }, active && styles.bold]}>{item.label}</Text>
            {item.badge !== undefined && (
              <View style={[styles.tabBadge, { backgroundColor: active ? "rgba(255,255,255,0.22)" : colors.surfaceAlt }]}>
                <Text style={[styles.tabBadgeText, { color: active ? colors.onAccent : colors.text }]}>{String(item.badge)}</Text>
              </View>
            )}
          </Pressable>
        );
      })}
    </View>
  );
}

const SEARCH_FROM = 10;
const PAGE = 50;

/** Danh sách các ListItem. Dài hơn 10 mục tự có ô tìm "list-search", dài hơn 50 mục hiện dần bằng nút "list-more". */
export function List({ children }: { children: ReactNode }) {
  const { colors, mode, preset } = useTheme();
  const [search, setSearch] = useState("");
  const [shown, setShown] = useState(PAGE);
  const all = Children.toArray(children);
  const words = all.map((item) => (
    isValidElement<ItemProps>(item) && item.type === ListItem
      ? plainText([item.props.title, item.props.detail, ...(item.props.tags ?? []).map((t) => t.label)].join(" "))
      : null
  ));
  const searchable = all.length > SEARCH_FROM && !words.includes(null);
  const wanted = searchable ? plainText(search.trim()) : "";
  const found = all.filter((_, i) => !wanted || words[i]?.includes(wanted));
  const left = found.length - shown;
  return (
    <View style={styles.stack}>
      {searchable && (
        <View style={styles.searchWrap}>
          <Field
            label="Tìm trong danh sách" testID="list-search"
            placeholder="Gõ từ khóa để lọc nhanh..."
            value={search} onChangeText={(text) => { setSearch(text); setShown(PAGE); }} autoCorrect={false}
          />
        </View>
      )}
      {found.length > 0 ? (
        <View style={[
          styles.list,
          cardShadow(mode),
          { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.cardRadius },
        ]}>
          {found.slice(0, shown)}
        </View>
      ) : (
        <EmptyText testID="list-no-match" message="Không có mục nào khớp." />
      )}
      {left > 0 && <Button title={`Xem thêm, còn ${left} mục`} testID="list-more" kind="secondary" onPress={() => setShown(shown + PAGE)} />}
    </View>
  );
}

type ItemProps = {
  title: string;
  detail?: string;
  /** Chữ nhỏ ở góc phải, thường là showTime(item.createdAt). */
  meta?: string;
  /** Các nhãn trạng thái / danh mục hiển thị dạng pill màu. */
  tags?: BadgeItem[];
  /** Tên người tạo để hiện avatar tròn chữ cái đầu. */
  avatar?: string;
  /** Icon tùy chọn ở đầu dòng. */
  icon?: IconName;
  testID: string;
  href: string;
};

/** Một dòng trong danh sách, hỗ trợ avatar, icon, badge màu và hiệu ứng nhấn mượt. */
export function ListItem({ title, detail, meta, tags, avatar, icon, testID, href }: ItemProps) {
  const { colors, preset } = useTheme();
  const apart = useWindowDimensions().width >= wide;
  const padV = preset.density === "compact" ? 10 : 14;
  return (
    <Pressable
      testID={testID} accessibilityRole="link" onPress={() => router.push(href as Href)}
      style={(state) => [
        styles.item,
        { borderBottomColor: colors.line, paddingVertical: padV },
        (state.pressed || hovered(state)) && { backgroundColor: colors.accentSoft },
      ]}
    >
      {avatar ? (
        <Avatar name={avatar} size={36} />
      ) : icon ? (
        <View style={[styles.itemIconBox, { backgroundColor: colors.accentSoft }]}>
          <Icon name={icon} size={18} color={colors.accent} />
        </View>
      ) : null}
      <View style={styles.itemText}>
        <Text style={[styles.itemTitle, { color: colors.text }]} numberOfLines={2}>{title}</Text>
        {!!detail && <Text style={[styles.itemDetail, { color: colors.muted }]} numberOfLines={2}>{detail}</Text>}
        {!!tags?.length && (
          <View style={styles.tagRow}>
            {tags.map((t, i) => <Badge key={i} label={t.label} tone={t.tone} />)}
          </View>
        )}
        {!!meta && !apart && <Text style={[styles.meta, { color: colors.muted }]}>{meta}</Text>}
      </View>
      {!!meta && apart && <Text style={[styles.meta, { color: colors.muted }]}>{meta}</Text>}
      <Icon name="chevron" size={18} color={colors.muted} />
    </Pressable>
  );
}

/** Thông báo lỗi có biểu tượng cảnh báo, testID "error" hoặc "<name>-error". */
export function ErrorText({ message, name }: { message: string | null; name?: string }) {
  const { colors, preset } = useTheme();
  if (!message) return null;
  return (
    <View style={[styles.errorBox, { backgroundColor: colors.dangerSoft, borderRadius: preset.radius }]}>
      <Icon name="alert" size={17} color={colors.danger} />
      <Text testID={name ? `${name}-error` : "error"} accessibilityRole="alert" style={[styles.errorText, { color: colors.danger }]}>{message}</Text>
    </View>
  );
}

/** Dòng chữ + minh họa SVG khi danh sách trống hoặc lọc không ra kết quả. */
export function EmptyText({ message, testID }: { message: string; testID: string }) {
  const { colors, preset } = useTheme();
  return (
    <View style={[styles.emptyBox, { borderColor: colors.line, backgroundColor: colors.surface, borderRadius: preset.cardRadius }]}>
      <EmptyIllustration accent={colors.accent} soft={colors.accentSoft} line={colors.line} />
      <Text testID={testID} style={[styles.emptyText, { color: colors.muted }]}>{message}</Text>
    </View>
  );
}

/** Hiện khung skeleton nhẹ khi đang tải, hoặc lỗi kèm nút thử lại. */
export function Loading({ error, onRetry, name }: { error: string | null; onRetry: () => Promise<void>; name?: string }) {
  const { colors, preset } = useTheme();
  if (!error) {
    return (
      <View
        testID={name ? `${name}-loading` : "loading"}
        accessibilityLabel="Đang tải"
        style={[styles.skeletonCard, { backgroundColor: colors.surface, borderColor: colors.line, borderRadius: preset.cardRadius }]}
      >
        <View style={[styles.skelLine, { width: "42%", height: 14, backgroundColor: colors.surfaceAlt }]} />
        <View style={[styles.skelLine, { width: "86%", height: 12, backgroundColor: colors.surfaceAlt }]} />
        <View style={[styles.skelLine, { width: "68%", height: 12, backgroundColor: colors.surfaceAlt }]} />
      </View>
    );
  }
  return (
    <View style={styles.stack}>
      <ErrorText message={error} name={name} />
      <Button title="Thử lại" testID={name ? `${name}-retry` : "retry"} kind="secondary" icon="refresh" onPress={onRetry} />
    </View>
  );
}

/** Xếp các ô nhập và nút theo cột. Khi nằm trên trang chính sẽ tự bọc trong Card nổi sạch đẹp. */
export function Form({ children }: { children: ReactNode }) {
  const place = useContext(Place);
  const { colors, mode, preset } = useTheme();
  const wrapped = place === "page";
  const pad = preset.density === "compact" ? 16 : 22;
  if (!wrapped) return <View style={styles.form}>{children}</View>;
  return (
    <View style={[
      styles.form,
      cardShadow(mode),
      { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.cardRadius, padding: pad },
    ]}>
      {children}
    </View>
  );
}

/** Các trường của một mục, chỉ để đọc. Trường trống hiện "Chưa có". */
export function ReadOnly({ rows }: { rows: { label: string; value: string | null; testID: string }[] }) {
  const { colors, mode, preset } = useTheme();
  const pad = preset.density === "compact" ? 16 : 22;
  return (
    <View style={[
      styles.sheet,
      cardShadow(mode),
      { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.cardRadius, padding: pad },
    ]}>
      {rows.map((row, i) => (
        <View key={row.testID} style={[styles.readRow, i > 0 && { borderTopWidth: 1, borderTopColor: colors.line, paddingTop: space.md }]}>
          <Text style={[styles.caption, { color: colors.muted }]}>{row.label}</Text>
          <Text testID={row.testID} style={[styles.value, { color: row.value ? colors.text : colors.muted }]}>{row.value || "Chưa có"}</Text>
        </View>
      ))}
    </View>
  );
}

/** Phần của chức năng con trong màn hình mục cha, ví dụ "Bình luận". */
export function Section({ title, children }: { title: string; children: ReactNode }) {
  const { colors } = useTheme();
  return (
    <View style={[styles.section, { borderTopColor: colors.line }]}>
      <Text accessibilityRole="header" aria-level={2} style={[styles.sectionTitle, { color: colors.text }]}>{title}</Text>
      <Place.Provider value="section">{children}</Place.Provider>
    </View>
  );
}

/** Một mục con trong Section: có avatar tròn chữ cái đầu, tên người tạo, thời gian và nội dung. */
export function Entry({ testID, owner, time, lines, children }: {
  testID: string;
  owner: string;
  time?: string;
  lines: string[];
  children?: ReactNode;
}) {
  const { colors, mode, preset } = useTheme();
  return (
    <View
      testID={testID}
      style={[
        styles.entry,
        cardShadow(mode),
        { backgroundColor: colors.surface, borderColor: colors.line, borderWidth: preset.borderWidth, borderRadius: preset.cardRadius },
      ]}
    >
      <View style={styles.entryTop}>
        <Avatar name={owner} size={32} />
        <View style={styles.entryHead}>
          <Text style={[styles.entryOwner, { color: colors.text }]}>{owner}</Text>
          {!!time && <Text style={[styles.meta, { color: colors.muted }]}>{showTime(time)}</Text>}
        </View>
      </View>
      <View style={styles.entryBody}>
        {lines.filter(Boolean).map((line, i) => <Text key={i} style={[styles.value, { color: colors.text }]}>{line}</Text>)}
      </View>
      {!!children && <Place.Provider value="entry"><View style={styles.row}>{children}</View></Place.Provider>}
    </View>
  );
}

/** Nút bật tắt có số đếm, ví dụ ủng hộ / thích. testID nút "<name>-toggle", số đếm "<name>-count". */
export function ToggleCount({ name, label, count, mine, onChange }: {
  name: string;
  label: string;
  count: number;
  mine: boolean;
  onChange: (mine: boolean) => Promise<void>;
}) {
  const { colors, preset } = useTheme();
  const running = useRef(false);
  async function press() {
    if (running.current) return;
    running.current = true;
    try {
      await onChange(!mine);
    } finally {
      running.current = false;
    }
  }
  return (
    <View style={[styles.row, styles.middle]}>
      <Pressable
        testID={`${name}-toggle`} role="switch" aria-checked={mine} aria-label={label} onPress={press}
        style={(s) => [
          styles.toggleCountBtn,
          {
            borderWidth: preset.borderWidth,
            borderColor: mine ? colors.accent : hovered(s) ? colors.muted : colors.line,
            backgroundColor: mine ? colors.accentSoft : colors.surface,
          },
        ]}
      >
        <Icon name="like" size={16} color={mine ? colors.accent : colors.muted} />
        <Text style={[styles.choiceText, { color: mine ? colors.accent : colors.text }, mine && styles.bold]}>{label}</Text>
      </Pressable>
      <View style={[styles.countPill, { backgroundColor: mine ? colors.accentSoft : colors.surfaceAlt }]}>
        <Text testID={`${name}-count`} style={[styles.count, { color: mine ? colors.accent : colors.muted }]}>{count}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  flex1: { flex: 1, minWidth: 0 },
  bold: { fontWeight: "700" },
  stack: { gap: space.md, alignItems: "stretch" },
  page: { flex: 1 },
  content: { width: "100%", alignSelf: "center", padding: space.md, paddingBottom: space.xl, gap: space.md },
  narrow: { paddingTop: space.lg },
  back: { alignSelf: "flex-start", paddingVertical: 6, paddingHorizontal: 10, borderRadius: 8, marginLeft: -10 },
  backText: { fontSize: 15, fontWeight: "600", fontFamily },
  screenHead: { gap: space.sm },
  screenHeadWide: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: space.md },
  title: { fontSize: 28, lineHeight: 36, fontWeight: "800", letterSpacing: -0.3, fontFamily },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 2, fontFamily },

  card: { gap: space.md },
  cardHead: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: space.sm },
  cardTitle: { fontSize: 17, lineHeight: 24, fontWeight: "700", fontFamily },

  avatar: { alignItems: "center", justifyContent: "center", flexShrink: 0 },
  avatarText: { fontWeight: "700", fontFamily },

  badge: { paddingHorizontal: 10, paddingVertical: 3, borderRadius: 999, alignSelf: "flex-start" },
  badgeText: { fontSize: 12.5, lineHeight: 17, fontWeight: "600", fontFamily },
  tagRow: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 4 },

  form: { gap: space.md, alignItems: "stretch" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: space.sm, alignItems: "center" },
  actionRow: { flexDirection: "row", flexWrap: "wrap", gap: space.sm, alignItems: "center", paddingTop: space.md, marginTop: space.xs, borderTopWidth: 1 },
  button: { paddingHorizontal: 18, flexDirection: "row", gap: 8, justifyContent: "center", alignItems: "center" },
  buttonNatural: { alignSelf: "flex-start", minWidth: 112 },
  buttonSmall: { minWidth: 0, paddingHorizontal: 12 },
  buttonTextSmall: { fontSize: 14 },
  buttonText: { fontSize: 15, fontWeight: "600", fontFamily },
  dimmed: { opacity: 0.6 },

  field: { gap: 6 },
  label: { fontSize: 14, fontWeight: "600", fontFamily },
  input: { paddingHorizontal: 13, paddingVertical: 10, fontSize: 15.5, fontFamily },
  multiline: { minHeight: 132, lineHeight: 23, textAlignVertical: "top" },
  multilineSmall: { minHeight: 80 },

  toggle: { paddingHorizontal: 12, flexDirection: "row", alignItems: "center", gap: space.sm },
  track: { width: 38, height: 22, padding: 2, borderRadius: 11 },
  trackOn: { alignItems: "flex-end" },
  thumb: { width: 18, height: 18, borderRadius: 9 },
  toggleText: { fontSize: 15, fontFamily },

  choice: { minHeight: 40, paddingHorizontal: 14, borderRadius: 999, flexDirection: "row", alignItems: "center", gap: 6 },
  choiceText: { fontSize: 14.5, fontFamily },

  filterBar: { padding: space.md, gap: space.md },

  summaryGrid: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  summaryCard: { flexGrow: 1, flexBasis: 170, minWidth: 150, padding: 14, gap: 6 },
  summaryTop: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  summaryValue: { fontSize: 22, lineHeight: 28, fontWeight: "800", fontVariant: ["tabular-nums"], fontFamily },
  miniIcon: { width: 28, height: 28, borderRadius: 8, alignItems: "center", justifyContent: "center" },

  chartList: { gap: 12 },
  chartRow: { gap: 5 },
  chartHead: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  chartTrack: { height: 10, borderRadius: 99, overflow: "hidden" },
  chartFill: { height: "100%", borderRadius: 99 },

  split: { gap: space.md },
  splitDesktop: { flexDirection: "row", alignItems: "flex-start", gap: space.lg },
  splitMain: { flex: 1.4, minWidth: 0, gap: space.md },
  splitAside: { flex: 1, minWidth: 0, gap: space.md },
  splitStack: { width: "100%", gap: space.md },

  tabs: { flexDirection: "row", flexWrap: "wrap", padding: 4, gap: 4 },
  tabBtn: { paddingHorizontal: 14, minHeight: 38, flexDirection: "row", alignItems: "center", gap: 6 },
  tabText: { fontSize: 14, fontWeight: "600", fontFamily },
  tabBadge: { paddingHorizontal: 7, paddingVertical: 1, borderRadius: 999 },
  tabBadgeText: { fontSize: 12, fontWeight: "700", fontVariant: ["tabular-nums"] },

  searchWrap: { maxWidth: 460 },
  list: { overflow: "hidden" },
  item: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 62, paddingHorizontal: space.md, borderBottomWidth: 1, marginBottom: -1 },
  itemIconBox: { width: 38, height: 38, borderRadius: 10, alignItems: "center", justifyContent: "center", flexShrink: 0 },
  itemText: { flex: 1, minWidth: 0, gap: 2 },
  itemTitle: { fontSize: 15.5, lineHeight: 22, fontWeight: "600", fontFamily },
  itemDetail: { fontSize: 14, lineHeight: 20, fontFamily },

  value: { fontSize: 15.5, lineHeight: 23, fontFamily },
  caption: { fontSize: 13.5, lineHeight: 19, fontWeight: "500", fontFamily },
  meta: { fontSize: 12.5, lineHeight: 18, fontVariant: ["tabular-nums"], fontFamily },

  section: { gap: space.md, marginTop: space.md, paddingTop: space.lg, borderTopWidth: 1 },
  sectionTitle: { fontSize: 19, lineHeight: 26, fontWeight: "700", fontFamily },
  entry: { gap: space.sm, padding: space.md },
  entryTop: { flexDirection: "row", alignItems: "center", gap: 10 },
  entryHead: { flex: 1, minWidth: 0, flexDirection: "row", flexWrap: "wrap", alignItems: "baseline", columnGap: space.sm },
  entryOwner: { fontSize: 14.5, lineHeight: 20, fontWeight: "700", fontFamily },
  entryBody: { gap: 4, paddingLeft: 42 },

  middle: { alignItems: "center" },
  toggleCountBtn: { minHeight: 40, paddingHorizontal: 14, borderRadius: 999, flexDirection: "row", alignItems: "center", gap: 7 },
  countPill: { minWidth: 34, height: 34, paddingHorizontal: 10, borderRadius: 999, alignItems: "center", justifyContent: "center" },
  count: { fontSize: 15, fontWeight: "700", fontVariant: ["tabular-nums"], fontFamily },

  sheet: { gap: space.md },
  readRow: { gap: 4 },

  errorBox: { flexDirection: "row", alignItems: "center", gap: 10, padding: 12 },
  errorText: { flex: 1, minWidth: 0, fontSize: 14.5, lineHeight: 20, fontWeight: "500", fontFamily },

  emptyBox: { alignItems: "center", gap: 12, paddingVertical: space.xl, paddingHorizontal: space.md, borderWidth: 1, borderStyle: "dashed" },
  emptyText: { fontSize: 15, lineHeight: 22, textAlign: "center", maxWidth: 380, fontFamily },

  skeletonCard: { padding: 20, gap: 12, borderWidth: 1 },
  skelLine: { borderRadius: 6 },
});
