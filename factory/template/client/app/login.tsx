import { Redirect, router } from "expo-router";
import { useState } from "react";
import { useSession } from "../src/session";
import { Button, ErrorText, Field, Form, Screen } from "../src/ui";

export default function Login() {
  const { user, signIn } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  if (user) return <Redirect href="/" />;

  async function submit() {
    setError(null);
    await signIn(email, password).catch((problem: Error) => setError(problem.message));
  }

  return (
    <Screen title="Đăng nhập">
      <Form>
        <Field
          label="Email" testID="login-email" value={email} onChangeText={setEmail}
          autoCapitalize="none" autoComplete="email" keyboardType="email-address"
        />
        <Field
          label="Mật khẩu" testID="login-password" value={password} onChangeText={setPassword}
          autoCapitalize="none" autoComplete="current-password" secureTextEntry onSubmitEditing={submit}
        />
        <ErrorText message={error} />
        <Button title="Đăng nhập" testID="login-submit" onPress={submit} />
        <Button title="Tạo tài khoản mới" testID="login-register" kind="secondary" onPress={() => router.replace("/register")} />
      </Form>
    </Screen>
  );
}
