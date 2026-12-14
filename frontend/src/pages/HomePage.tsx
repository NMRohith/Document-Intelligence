import { ArrowRight, ChartColumn, Files, Image, MessageSquareText, Table, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { getDocuments, getMe } from "../api";
import FileIcon from "../components/FileIcon";
import type { DocumentInfo } from "../types";
import { pageWord, plural } from "../utils";

const ideas = [
  { icon: MessageSquareText, text: "Summarize the key points of my document" },
  { icon: Table, text: "Compare the main options in a table" },
  { icon: ChartColumn, text: "Create a chart of the most important numbers" },
  { icon: Image, text: "Show me the diagrams or pictures in my document" },
];

export default function HomePage({ userName }: { userName: string }) {
  const [documents, setDocuments] = useState<DocumentInfo[] | null>(null); // null = loading
  const [questionsLeft, setQuestionsLeft] = useState<number>();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getMe()
      .then((me) => setQuestionsLeft(me.questions_left))
      .catch(() => {}); // the number then simply stays empty
    getDocuments()
      .then(setDocuments)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load documents."));
  }, []);

  const pictures = documents?.reduce((total, doc) => total + (doc.image_count ?? 0), 0);
  const stats = [
    { label: "Documents", value: documents?.length },
    { label: "Pictures found", value: pictures },
    { label: "Questions left today", value: questionsLeft },
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <section className="rounded-3xl bg-gradient-to-br from-brand-950 via-brand-900 to-brand-700 p-6 text-white sm:p-10">
        <p className="truncate text-sm text-brand-200">Hello, {userName.split(/[ @]/)[0]}</p>
        <h1 className="mt-2 max-w-xl text-3xl font-bold tracking-tight sm:text-4xl">
          What would you like to know today?
        </h1>
        <p className="mt-3 max-w-xl text-brand-100">
          Upload your files, ask anything, and check every answer against its source.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/chat" className="button bg-white text-brand-900 hover:bg-brand-50">
            <MessageSquareText className="h-4 w-4" aria-hidden="true" /> Ask a question
          </Link>
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 rounded-xl border border-white/30 px-5 py-2.5 text-sm font-semibold hover:bg-white/10"
          >
            <Upload className="h-4 w-4" aria-hidden="true" /> Upload a document
          </Link>
        </div>
      </section>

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

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="font-semibold">Try asking</h2>
          <ul className="mt-3 space-y-1">
            {ideas.map(({ icon: Icon, text }) => (
              <li key={text}>
                <Link
                  to="/chat"
                  state={{ question: text }}
                  className="group flex items-center gap-3 rounded-xl p-2.5 text-sm text-slate-700 hover:bg-brand-50"
                >
                  <span className="rounded-lg bg-brand-50 p-2 text-brand-600 group-hover:bg-white">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <span className="flex-1">{text}</span>
                  <ArrowRight className="h-4 w-4 text-slate-300 group-hover:text-brand-600" aria-hidden="true" />
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Recent documents</h2>
            <Link to="/documents" className="text-sm font-medium text-brand-600 hover:underline">
              View all
            </Link>
          </div>
          {documents?.length === 0 && (
            <div className="py-8 text-center text-sm text-slate-500">
              <Files className="mx-auto mb-2 h-8 w-8 text-slate-300" aria-hidden="true" />
              Nothing here yet. Upload your first document.
            </div>
          )}
          <ul className="mt-3 space-y-1">
            {documents?.slice(0, 4).map((doc) => (
              <li key={doc.id} className="flex items-center gap-3 p-2">
                <FileIcon filename={doc.filename} />
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">{doc.filename}</p>
                  <p className="text-xs text-slate-500">
                    {plural(doc.page_count, pageWord(doc.filename))} ·{" "}
                    {new Date(doc.uploaded_at).toLocaleDateString()}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
