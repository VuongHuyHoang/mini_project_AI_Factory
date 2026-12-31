import { Redirect, router } from "expo-router";
import { useState } from "react";
import { useSession } from "../src/session";
import { AuthScreen } from "../src/shell";
import { Button, ErrorText, Field, Form } from "../src/ui";

export default function Register() {
  const { user, register } = useSession();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  if (user) return <Redirect href="/" />;

  async function submit() {
    setError(null);
    await register(name, email, password).catch((problem: Error) => setError(problem.message));
  }

  return (
    <AuthScreen title="Tạo tài khoản" subtitle="Tạo nhanh tài khoản mới để bắt đầu làm việc.">
      <Form>
        <Field label="Họ tên" testID="register-name" value={name} onChangeText={setName} autoComplete="name" />
        <Field
          label="Email" testID="register-email" value={email} onChangeText={setEmail}
          autoCapitalize="none" autoComplete="email" keyboardType="email-address"
        />
        <Field
          label="Mật khẩu, ít nhất 8 ký tự" testID="register-password" value={password} onChangeText={setPassword}
          autoCapitalize="none" autoComplete="new-password" secureTextEntry
        />
        <ErrorText message={error} />
        <Button title="Tạo tài khoản" testID="register-submit" onPress={submit} />
        <Button title="Tôi đã có tài khoản" testID="register-login" kind="secondary" onPress={() => router.replace("/login")} />
      </Form>
    </AuthScreen>
  );
}
