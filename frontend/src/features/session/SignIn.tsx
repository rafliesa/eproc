import { useMutation } from "@tanstack/react-query";
import { signIn } from "./api";

export function SignIn({ onSuccess }: { onSuccess: () => void }) {
  const login = useMutation({ mutationFn: signIn, onSuccess });
  return (
    <main className="session-card">
      <div className="brand">
        <img src="/mark.svg" alt="" width="33" height="33" />
        <span>eProc</span>
      </div>
      <h1>Masuk</h1>
      <p>Ruang kerja internal PT Kharisma Cipta Kreasi.</p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          login.mutate(
            String(new FormData(event.currentTarget).get("password")),
          );
        }}
      >
        {/* Gives password managers a stable account name. */}
        <input
          type="text"
          name="username"
          value="eproc"
          autoComplete="username"
          readOnly
          hidden
        />
        <label htmlFor="password">Kata sandi</label>
        <input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          autoFocus
          onChange={() => login.reset()}
          aria-invalid={login.isError}
          aria-describedby={login.isError ? "login-error" : undefined}
        />
        {login.isError && (
          <p role="alert" id="login-error">
            {login.error.message}
          </p>
        )}
        <button className="primary" disabled={login.isPending}>
          {login.isPending ? "Memeriksa…" : "Masuk"}
        </button>
      </form>
    </main>
  );
}
