import { useEffect, useState } from "react";
import { getUsers } from "../api";
import type { Person } from "../types";

const signInMethods: Record<string, string> = {
  "google.com": "Google",
  "github.com": "GitHub",
  password: "Email",
};

/** Everyone who uses the app. Only the owner can open this page. */
export default function PeoplePage() {
  const [people, setPeople] = useState<Person[] | null>(null); // null = loading
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getUsers()
      .then(setPeople)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load the users."));
  }, []);

  const today = new Date().toDateString();
  const stats = [
    { label: "People", value: people?.length },
    {
      label: "Here today",
      value: people?.filter((person) => new Date(person.last_seen_at).toDateString() === today).length,
    },
    {
      label: "Questions today",
      value: people?.reduce((total, person) => total + person.questions_today, 0),
    },
  ];
  const found = people?.filter((person) =>
    `${person.name} ${person.email} ${person.profession}`.toLowerCase().includes(search.trim().toLowerCase()),
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">People</h1>
        <p className="mt-1 text-sm text-slate-500">
          Everyone who has filled in a profile. Only you can see this page.
        </p>
      </div>

      {error && (
        <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
      )}

      <section className="grid grid-cols-3 gap-3 sm:gap-4">
        {stats.map((stat) => (
          <div key={stat.label} className="card p-4 sm:p-5">
            <p className="text-2xl font-bold sm:text-3xl">{stat.value ?? "–"}</p>
            <p className="mt-1 text-xs text-slate-500 sm:text-sm">{stat.label}</p>
          </div>
        ))}
      </section>

      <input
        type="search"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        aria-label="Search people"
        placeholder="Search by name, email or profession"
        className="input"
      />

      {/* On a narrow screen the table scrolls sideways inside its card. */}
      <div className="card overflow-x-auto">
        <table className="w-full text-left text-sm whitespace-nowrap">
          <thead className="bg-slate-50 text-xs text-slate-500">
            <tr>
              <th className="px-4 py-3 font-medium">Person</th>
              <th className="px-4 py-3 font-medium">Age</th>
              <th className="px-4 py-3 font-medium">Profession</th>
              <th className="px-4 py-3 font-medium">Joined</th>
              <th className="px-4 py-3 font-medium">Last seen</th>
              <th className="px-4 py-3 text-right font-medium">Documents</th>
              <th className="px-4 py-3 text-right font-medium">Questions</th>
            </tr>
          </thead>
          <tbody>
            {found?.map((person) => (
              <tr key={person.email + person.joined_at} className="border-t border-slate-200">
                <td className="max-w-60 px-4 py-3">
                  <p className="truncate font-medium" title={person.name}>{person.name}</p>
                  <p className="truncate text-xs text-slate-500" title={person.email}>{person.email}</p>
                </td>
                <td className="px-4 py-3">{person.age}</td>
                <td className="max-w-48 truncate px-4 py-3" title={person.profession}>{person.profession}</td>
                <td className="px-4 py-3">
                  {new Date(person.joined_at).toLocaleDateString()}
                  <span className="block text-xs text-slate-500">
                    with {signInMethods[person.sign_in_method] ?? person.sign_in_method}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {new Date(person.last_seen_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}
                </td>
                <td className="px-4 py-3 text-right">{person.document_count}</td>
                <td className="px-4 py-3 text-right">
                  {person.questions_total}
                  <span className="block text-xs text-slate-500">{person.questions_today} today</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!people && !error && <p className="p-6 text-center text-sm text-slate-500">Loading…</p>}
        {found?.length === 0 && <p className="p-6 text-center text-sm text-slate-500">Nobody found.</p>}
      </div>
    </div>
  );
}
