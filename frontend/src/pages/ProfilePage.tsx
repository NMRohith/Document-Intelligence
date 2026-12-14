import { useState, type FormEvent } from "react";
import { saveProfile } from "../api";
import { signOut } from "../firebase";
import type { Me, Profile } from "../types";

// The choices in the dropdown. Add or remove lines to change them.
const professions = [
  "Student",
  "Teacher or professor",
  "Researcher or scientist",
  "Software or IT professional",
  "Engineer",
  "Doctor or healthcare worker",
  "Business owner",
  "Manager",
  "Finance or accounting",
  "Sales or marketing",
  "Lawyer or legal professional",
  "Designer or artist",
  "Writer or journalist",
  "Government employee",
  "Homemaker",
  "Retired",
  "Looking for work",
  "Other",
];

interface Props {
  profile: Profile | null; // null for a new user
  suggestedName?: string; // Google and GitHub tell us the name
  onSaved: (me: Me) => void;
}

export default function ProfilePage({ profile, suggestedName = "", onSaved }: Props) {
  const [name, setName] = useState(profile?.name ?? suggestedName);
  const [birthDate, setBirthDate] = useState(profile?.birth_date ?? "");
  // A profession that is not in the list (any more) has to be chosen again.
  const [profession, setProfession] = useState(
    professions.find((option) => option === profile?.profession) ?? "",
  );
  const [isSaving, setIsSaving] = useState(false);
  const [isSaved, setIsSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setIsSaved(false);
    setIsSaving(true);
    try {
      const me = await saveProfile({ name, birth_date: birthDate, profession });
      setIsSaved(true);
      onSaved(me);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your profile.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="card mx-auto max-w-md p-6 sm:p-8">
      <h1 className="text-2xl font-bold tracking-tight">
        {profile ? "Your profile" : "Tell us about you"}
      </h1>
      <p className="mt-1 text-sm text-slate-500">
        {profile ? "Change your details here." : "One last step before you start."}
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <label className="block text-sm font-medium text-slate-700">
          <span className="mb-1.5 block">Name</span>
          <input
            required
            pattern=".*\S.*"
            title="Please enter your name"
            maxLength={80}
            autoComplete="name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            className="input"
          />
        </label>
        <label className="block text-sm font-medium text-slate-700">
          <span className="mb-1.5 block">Date of birth</span>
          <input
            type="date"
            required
            min="1900-01-01"
            max={new Date().toISOString().slice(0, 10)}
            autoComplete="bday"
            value={birthDate}
            onChange={(event) => setBirthDate(event.target.value)}
            className="input"
          />
        </label>
        <label className="block text-sm font-medium text-slate-700">
          <span className="mb-1.5 block">Profession</span>
          <select
            required
            value={profession}
            onChange={(event) => setProfession(event.target.value)}
            className="input"
          >
            <option value="" disabled>
              Choose your profession
            </option>
            {professions.map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
        </label>

        <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
          The owner of this app can see your name, email, age, profession, and how much you use the
          app. Other users can't.
        </p>
        {error && (
          <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}
        {isSaved && (
          <p role="status" className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">
            Your profile is saved.
          </p>
        )}
        <button type="submit" disabled={isSaving} className="button w-full py-3">
          {isSaving ? "Saving…" : profile ? "Save changes" : "Continue"}
        </button>
      </form>

      {!profile && (
        <button
          type="button"
          onClick={signOut}
          className="mt-4 w-full text-sm font-medium text-slate-500 hover:underline"
        >
          Sign out
        </button>
      )}
    </div>
  );
}
