// Các thành phần giao diện dùng chung. Màn hình mới nên ghép từ đây.
import { router, type Href } from "expo-router";
import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View, type TextInputProps,
} from "react-native";
import { color, maxWidth, radius, space } from "./theme";

/** Khung của một màn hình. back là nơi nút quay lại dẫn tới. */
export function Screen({ title, back, children }: {
  title: string;
  back?: { href: string; title: string };
  children: ReactNode;
}) {
  return (
    <ScrollView style={styles.page} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      {back && (
        <Pressable
          testID="back" accessibilityRole="link" style={styles.back}
          onPress={() => router.dismissTo(back.href as Href)}
        >
          <Text style={styles.backText}>‹ {back.title}</Text>
        </Pressable>
      )}
      <Text accessibilityRole="header" style={styles.title}>{title}</Text>
      {children}
    </ScrollView>
  );
}

/** Nút tự khóa đến khi onPress xong, nên bấm nhanh nhiều lần chỉ chạy một lần. */
export function Button({ title, testID, onPress, kind = "primary" }: {
  title: string;
  testID: string;
  onPress: () => void | Promise<void>;
  kind?: "primary" | "secondary" | "danger";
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

  const look = buttonLooks[kind];
  return (
    <Pressable
      testID={testID} accessibilityRole="button" accessibilityState={{ busy, disabled: busy }} onPress={press}
      style={({ pressed }) => [styles.button, look.box, (pressed || busy) && styles.dimmed]}
    >
      <Text style={[styles.buttonText, look.text]}>{title}</Text>
    </Pressable>
  );
}

/** Nút xóa, phải bấm xác nhận thêm một lần. Nút xác nhận có testID là "<testID>-confirm". */
export function DeleteButton({ title, testID, onConfirm }: {
  title: string;
  testID: string;
  onConfirm: () => Promise<void>;
}) {
  const [asking, setAsking] = useState(false);
  if (!asking) return <Button title={title} testID={testID} kind="danger" onPress={() => setAsking(true)} />;
  return (
    <View style={styles.row}>
      <Button title="Xóa hẳn" testID={`${testID}-confirm`} kind="danger" onPress={onConfirm} />
      <Button title="Giữ lại" testID={`${testID}-cancel`} kind="secondary" onPress={() => setAsking(false)} />
    </View>
  );
}

/** Ô nhập có nhãn. Nhận mọi thuộc tính của TextInput. */
export function Field({ label, multiline, style, ...input }: TextInputProps & { label: string; testID: string }) {
  const [focused, setFocused] = useState(false);
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        accessibilityLabel={label} multiline={multiline} placeholderTextColor={color.muted}
        onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
        style={[styles.input, multiline && styles.multiline, focused && styles.inputFocused, style]}
        {...input}
      />
    </View>
  );
}

/** Nút bật tắt, hiện chữ của trạng thái hiện tại, ví dụ "Đã xong" và "Chưa xong". */
export function Toggle({ label, testID, value, onChange, on, off }: {
  label: string;
  testID: string;
  value: boolean;
  onChange: (value: boolean) => void;
  on: string;
  off: string;
}) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <Pressable
        testID={testID} role="switch" aria-checked={value} aria-label={label} onPress={() => onChange(!value)}
        style={[styles.toggle, value && styles.chosen]}
      >
        <Text style={[styles.toggleText, value && styles.chosenText]}>{value ? on : off}</Text>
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
  /** Cho phép bấm lại lựa chọn đang chọn để bỏ trống. */
  clearable?: boolean;
}) {
  return (
    <View style={styles.field} role="radiogroup" aria-label={label}>
      <Text style={styles.label}>{label}</Text>
      <View style={styles.row}>
        {choices.map((choice) => {
          const chosen = choice.value === value;
          return (
            <Pressable
              key={choice.value} testID={`${testID}-${choice.value}`} role="radio" aria-checked={chosen}
              onPress={() => onChange(chosen && clearable ? null : choice.value)} style={[styles.choice, chosen && styles.chosen]}
            >
              <Text style={[styles.toggleText, chosen && styles.chosenText]}>{choice.label}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

/** Chữ trong ô nhập thành giá trị gửi lên API: ô trống là null. */
export function readOptional(text: string): string | null {
  return text.trim() || null;
}

/** Như trên cho ô số nguyên. Không phải số thì gửi nguyên chữ để API báo lỗi, không tự bỏ đi. */
export function readInteger(text: string): number | string | null {
  return /^\s*-?\d+\s*$/.test(text) ? Number(text) : readOptional(text);
}

export function List({ children }: { children: ReactNode }) {
  return <View style={styles.list}>{children}</View>;
}

/** Một dòng trong danh sách, bấm vào để mở. */
export function ListItem({ title, detail, testID, href }: {
  title: string;
  detail?: string;
  testID: string;
  href: string;
}) {
  return (
    <Pressable
      testID={testID} accessibilityRole="link" onPress={() => router.push(href as Href)}
      style={({ pressed }) => [styles.item, pressed && styles.itemPressed]}
    >
      <View style={styles.itemText}>
        <Text style={styles.itemTitle} numberOfLines={2}>{title}</Text>
        {!!detail && <Text style={styles.itemDetail} numberOfLines={1}>{detail}</Text>}
      </View>
      <Text style={styles.chevron}>›</Text>
    </Pressable>
  );
}

export function ErrorText({ message }: { message: string | null }) {
  if (!message) return null;
  return <Text testID="error" accessibilityRole="alert" style={styles.error}>{message}</Text>;
}

export function EmptyText({ message, testID }: { message: string; testID: string }) {
  return <Text testID={testID} style={styles.empty}>{message}</Text>;
}

/** Hiện khi dữ liệu đang tải, hoặc lỗi kèm nút thử lại. */
export function Loading({ error, onRetry }: { error: string | null; onRetry: () => Promise<void> }) {
  if (!error) return <ActivityIndicator testID="loading" color={color.accent} style={styles.loading} />;
  return (
    <View style={styles.form}>
      <ErrorText message={error} />
      <Button title="Thử lại" testID="retry" kind="secondary" onPress={onRetry} />
    </View>
  );
}

/** Xếp các ô nhập và nút theo cột. */
export function Form({ children }: { children: ReactNode }) {
  return <View style={styles.form}>{children}</View>;
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: color.page },
  content: { width: "100%", maxWidth, alignSelf: "center", padding: space.md, paddingBottom: space.xl, gap: space.md },
  back: { alignSelf: "flex-start", paddingVertical: space.sm },
  backText: { color: color.accent, fontSize: 16 },
  title: { fontSize: 28, lineHeight: 36, fontWeight: "700", color: color.text },
  form: { gap: space.md, alignItems: "stretch" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  button: { minHeight: 48, paddingHorizontal: space.lg, borderRadius: radius, borderWidth: 1, justifyContent: "center", alignItems: "center" },
  buttonText: { fontSize: 16, fontWeight: "600" },
  dimmed: { opacity: 0.6 },
  field: { gap: space.xs },
  label: { fontSize: 14, fontWeight: "600", color: color.text },
  input: { minHeight: 48, paddingHorizontal: 12, paddingVertical: 10, borderWidth: 1, borderColor: color.line, borderRadius: radius, backgroundColor: color.surface, color: color.text, fontSize: 16 },
  inputFocused: { borderColor: color.accent },
  multiline: { minHeight: 140, textAlignVertical: "top" },
  toggle: { minHeight: 48, paddingHorizontal: 12, borderWidth: 1, borderColor: color.line, borderRadius: radius, backgroundColor: color.surface, justifyContent: "center" },
  choice: { minHeight: 44, paddingHorizontal: space.md, borderWidth: 1, borderColor: color.line, borderRadius: radius, backgroundColor: color.surface, justifyContent: "center" },
  toggleText: { fontSize: 16, color: color.text },
  chosen: { borderColor: color.accent, backgroundColor: color.accentSoft },
  chosenText: { color: color.accent, fontWeight: "600" },
  list: { borderWidth: 1, borderColor: color.line, borderRadius: radius, backgroundColor: color.surface, overflow: "hidden" },
  item: { flexDirection: "row", alignItems: "center", gap: space.sm, minHeight: 60, paddingHorizontal: space.md, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: color.line, marginBottom: -1 },
  itemPressed: { backgroundColor: color.accentSoft },
  itemText: { flex: 1, minWidth: 0, gap: 2 },
  itemTitle: { fontSize: 16, lineHeight: 22, fontWeight: "600", color: color.text },
  itemDetail: { fontSize: 14, lineHeight: 20, color: color.muted },
  chevron: { fontSize: 22, color: color.muted },
  error: { padding: 12, borderRadius: radius, backgroundColor: color.dangerSoft, color: color.danger, fontSize: 15, lineHeight: 21, overflow: "hidden" },
  empty: { paddingVertical: space.xl, textAlign: "center", color: color.muted, fontSize: 16 },
  loading: { paddingVertical: space.xl },
});

const buttonLooks = {
  primary: StyleSheet.create({ box: { backgroundColor: color.accent, borderColor: color.accent }, text: { color: "#FFFFFF" } }),
  secondary: StyleSheet.create({ box: { backgroundColor: color.surface, borderColor: color.line }, text: { color: color.text } }),
  danger: StyleSheet.create({ box: { backgroundColor: color.surface, borderColor: color.danger }, text: { color: color.danger } }),
};
