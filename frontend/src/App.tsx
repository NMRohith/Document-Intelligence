import type { User } from "firebase/auth";
import { useEffect, useState } from "react";
import { Route, Routes } from "react-router";
import { getMe } from "./api";
import Sidebar from "./components/Sidebar";
import { signOut, watchUser } from "./firebase";
import ChatPage from "./pages/ChatPage";
import DocumentsPage from "./pages/DocumentsPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import PeoplePage from "./pages/PeoplePage";
import ProfilePage from "./pages/ProfilePage";
import UploadPage from "./pages/UploadPage";
import type { Me } from "./types";

export default function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined); // undefined = checking
  useEffect(() => watchUser(setUser), []);

  if (user === undefined) return <p className="p-8 text-center text-slate-500">Loading…</p>;
  if (user === null) return <LoginPage />;
  // The key starts everything afresh when a different user signs in.
  return <SignedInApp key={user.uid} user={user} />;
}

/** Asks for a profile the first time. After that, shows the app. */
function SignedInApp({ user }: { user: User }) {
  const [me, setMe] = useState<Me | null>(null); // null = loading
  const [error, setError] = useState<string | null>(null);

  function load() {
    setError(null);
    getMe()
      .then(setMe)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load your profile."));
  }
  useEffect(load, []);

  if (error) {
    return (
      <div className="mx-auto max-w-md space-y-4 p-8 text-center">
        <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
        <div className="flex justify-center gap-3">
          <button type="button" onClick={load} className="button">
            Try again
          </button>
          <button type="button" onClick={signOut} className="button-light">
            Sign out
          </button>
        </div>
      </div>
    );
  }
  if (!me) return <p className="p-8 text-center text-slate-500">Loading…</p>;

  if (!me.profile) {
    return (
      <main className="min-h-screen bg-slate-50 p-4 text-slate-900 sm:py-16">
        <ProfilePage profile={null} suggestedName={user.displayName ?? ""} onSaved={setMe} />
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 lg:flex">
      <Sidebar userName={me.profile.name} isOwner={me.is_owner} />
      <main className="min-w-0 flex-1 p-4 lg:p-8">
        <Routes>
          <Route path="/" element={<HomePage userName={me.profile.name} />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/chat" element={<ChatPage userId={user.uid} />} />
          <Route path="/profile" element={<ProfilePage profile={me.profile} onSaved={setMe} />} />
          {me.is_owner && <Route path="/people" element={<PeoplePage />} />}
          <Route path="*" element={<p className="text-center text-slate-600">Page not found.</p>} />
        </Routes>
      </main>
    </div>
  );
}
