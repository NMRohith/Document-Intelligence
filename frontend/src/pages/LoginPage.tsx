import { FileText, Lock, MessageSquareText, Quote, Sparkles } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import {
  createAccount,
  isSignInSetUp,
  sendPasswordReset,
  signIn,
  signInError,
  signInWithEmail,
} from "../firebase";

type Mode = "sign-in" | "create" | "reset";

const texts = {
  "sign-in": { title: "Welcome back", subtitle: "Sign in to your documents", button: "Sign in" },
  create: { title: "Create your account", subtitle: "It's free", button: "Create account" },
  reset: { title: "Reset password", subtitle: "We'll email you a link", button: "Send link" },
};

const features = [
  { icon: MessageSquareText, text: "Ask questions in plain language" },
  { icon: Quote, text: "Check every answer against its source" },
  { icon: Sparkles, text: "Read text, tables, pictures and scanned pages" },
  { icon: Lock, text: "Other users can't see your documents" },
];

export default function LoginPage() {
  const [mode, setMode] = useState<Mode>("sign-in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function changeMode(newMode: Mode) {
    setMode(newMode);
    setError(null);
    setNotice(null);
  }

  /** Run one sign-in action. When it works, App notices the new user and shows the app. */
  async function run(action: () => Promise<void>) {
    setError(null);
    setNotice(null);
    setIsBusy(true);
    try {
      await action();
    } catch (err) {
      setError(signInError(err));
    } finally {
      setIsBusy(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      if (mode === "sign-in") await signInWithEmail(email, password);
      if (mode === "create") await createAccount(email, password);
      if (mode === "reset") {
        await sendPasswordReset(email);
        setNotice("If this email has an account, a link is on its way. Check your spam folder too.");
      }
    });
  }

  return (
    <main className="grid min-h-screen bg-white text-slate-900 lg:grid-cols-2">
      <section className="relative hidden overflow-hidden bg-gradient-to-br from-brand-950 via-brand-900 to-brand-700 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <Logo />
        <div>
          <h2 className="max-w-md text-4xl leading-tight font-bold tracking-tight">
            Get answers from your documents, with proof.
          </h2>
          <ul className="mt-8 space-y-4">
            {features.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-brand-100">
                <span className="rounded-lg bg-white/10 p-2">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>
        <ExampleAnswer />
      </section>

      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-10 text-brand-900 lg:hidden">
            <Logo />
          </div>
          <h1 className="text-3xl font-bold tracking-tight">{texts[mode].title}</h1>
          <p className="mt-1 text-slate-500">{texts[mode].subtitle}</p>

          {!isSignInSetUp && (
            <p className="mt-6 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              Sign-in is not set up yet. Follow "Setting up sign-in" in README.md, then restart the
              frontend.
            </p>
          )}

          {isSignInSetUp && mode !== "reset" && (
            <>
              <div className="mt-8 grid grid-cols-2 gap-3">
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => run(() => signIn("Google"))}
                  className="button-light"
                >
                  <GoogleLogo /> Google
                </button>
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => run(() => signIn("GitHub"))}
                  className="button-light"
                >
                  <GitHubLogo /> GitHub
                </button>
              </div>
              <div className="my-6 flex items-center gap-3 text-sm text-slate-400">
                <span className="h-px flex-1 bg-slate-200" />
                or use your email
                <span className="h-px flex-1 bg-slate-200" />
              </div>
            </>
          )}

          {isSignInSetUp && (
            <form onSubmit={handleSubmit} className={mode === "reset" ? "mt-8 space-y-4" : "space-y-4"}>
              <Field label="Email">
                <input
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="you@example.com"
                  className="input"
                />
              </Field>
              {mode !== "reset" && (
                <Field label="Password">
                  <input
                    type="password"
                    required
                    minLength={mode === "create" ? 8 : undefined}
                    autoComplete={mode === "create" ? "new-password" : "current-password"}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    placeholder={mode === "create" ? "At least 8 characters" : "Your password"}
                    className="input"
                  />
                </Field>
              )}
              {mode === "sign-in" && (
                <TextButton onClick={() => changeMode("reset")}>Forgot password?</TextButton>
              )}
              <button type="submit" disabled={isBusy} className="button w-full py-3">
                {isBusy ? "Please wait…" : texts[mode].button}
              </button>
            </form>
          )}

          {error && (
            <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {error}
            </p>
          )}
          {notice && (
            <p role="status" className="mt-4 rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">
              {notice}
            </p>
          )}

          {isSignInSetUp && (
            <p className="mt-8 text-center text-sm text-slate-500">
              {mode === "sign-in" ? "New here? " : "Already have an account? "}
              <TextButton onClick={() => changeMode(mode === "sign-in" ? "create" : "sign-in")}>
                {mode === "sign-in" ? "Create an account" : "Sign in"}
              </TextButton>
            </p>
          )}
          <p className="mt-6 text-center text-xs text-slate-500">
            This is a demo project for adults (18+). Please don't upload private documents.
          </p>
        </div>
      </section>
    </main>
  );
}

function Logo() {
  return (
    <p className="flex items-center gap-2 text-lg font-semibold tracking-tight">
      <span className="rounded-lg bg-brand-500 p-1.5 text-white">
        <FileText className="h-5 w-5" aria-hidden="true" />
      </span>
      Document Intelligence
    </p>
  );
}

/** A made-up answer that shows new visitors what the app does. */
function ExampleAnswer() {
  return (
    <div className="max-w-md rounded-2xl border border-white/15 bg-white/10 p-5 text-sm">
      <p className="text-xs font-medium text-brand-200">Example</p>
      <p className="mt-2 font-medium">How many vacation days do I get?</p>
      <p className="mt-2 text-brand-100">
        You get 20 paid days each year, and can carry over up to five.{" "}
        <span className="rounded bg-white/20 px-1.5 text-xs font-semibold text-white">1</span>
      </p>
      <p className="mt-3 flex items-center gap-2 border-t border-white/15 pt-3 text-xs text-brand-200">
        <FileText className="h-4 w-4" aria-hidden="true" /> employee-handbook.pdf, page 4
      </p>
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      <span className="mb-1.5 block">{label}</span>
      {children}
    </label>
  );
}

function TextButton({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="text-sm font-semibold text-brand-600 hover:underline"
    >
      {children}
    </button>
  );
}

function GoogleLogo() {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
      <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5a5.5 5.5 0 0 1-2.4 3.6v3H20c2.2-2.1 3.5-5.1 3.5-8.8z" />
      <path fill="#34A853" d="M12 24c3.2 0 6-1.1 7.9-2.9l-3.9-3c-1.1.7-2.4 1.2-4 1.2-3.1 0-5.800-2.1-6.700-5H1.300v3.100A12 12 0 0 0 12 24z" />
      <path fill="#FBBC05" d="M5.300 14.300a7.200 7.200 0 0 1 0-4.600V6.600h-4a12 12 0 0 0 0 10.800l4-3.100z" />
      <path fill="#EA4335" d="M12 4.800c1.800 0 3.300.6 4.600 1.800L20 3.200A12 12 0 0 0 1.300 6.600l4 3.100c.9-2.900 3.600-4.900 6.700-4.900z" />
    </svg>
  );
}

function GitHubLogo() {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
      <path fill="#181717" d="M12 .3a12 12 0 0 0-3.800 23.400c.6.1.8-.3.8-.6v-2c-3.300.7-4-1.600-4-1.600-.6-1.400-1.400-1.800-1.400-1.800-1-.7.1-.7.1-.7 1.200 0 1.900 1.200 1.900 1.200 1 1.800 2.800 1.300 3.500 1 0-.8.4-1.300.7-1.600-2.700-.3-5.500-1.300-5.500-6 0-1.200.5-2.300 1.300-3.100-.2-.4-.6-1.600 0-3.200 0 0 1-.3 3.400 1.200a11.500 11.500 0 0 1 6 0c2.300-1.500 3.300-1.200 3.300-1.200.6 1.600.2 2.800 0 3.200.9.8 1.300 1.900 1.300 3.200 0 4.600-2.800 5.600-5.500 5.900.5.4.9 1 .9 2.200v3.300c0 .3.1.7.8.6A12 12 0 0 0 12 .3" />
    </svg>
  );
}
