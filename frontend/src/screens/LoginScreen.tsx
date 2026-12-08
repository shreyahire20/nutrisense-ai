/** Login / signup screen (FR-01). Errors from the API are shown inline (AC-6). */
import { useState, type FormEvent } from "react";
import type { LoginRequest, SignupRequest } from "../api/client";
import { AppIcon, Button, Card, Field, Notice, Screen } from "../ui";

interface Props {
  onLogin: (payload: LoginRequest) => Promise<void>;
  onSignup: (payload: SignupRequest) => Promise<void>;
}

export default function LoginScreen({ onLogin, onSignup }: Props) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "login") {
        await onLogin({ email, password });
      } else {
        await onSignup({ email, password, name: name.trim() || null });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      hero
      title={
        <>
          <AppIcon />
          NutriSense AI
        </>
      }
      subtitle={mode === "login" ? "Log in to continue." : "Create your account to get started."}
    >
      <form onSubmit={handleSubmit} className="stack">
        <Card>
          <div className="stack">
            {mode === "signup" && (
              <Field
                label="Name (optional)"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                autoComplete="name"
              />
            )}
            <Field
              label="Email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              inputMode="email"
              required
            />
            <Field
              label="Password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              minLength={mode === "signup" ? 8 : undefined}
              required
            />
          </div>
        </Card>

        {error && <Notice tone="error">{error}</Notice>}

        <Button type="submit" size="large" block disabled={busy}>
          {mode === "login" ? "Log in" : "Sign up"}
        </Button>
        <Button
          variant="plain"
          onClick={() => {
            setMode(mode === "login" ? "signup" : "login");
            setError(null);
          }}
        >
          {mode === "login" ? "New here? Create an account" : "Already have an account? Log in"}
        </Button>
      </form>
    </Screen>
  );
}
