import { Search, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { getDocuments } from "../api";
import DocumentCard from "../components/DocumentCard";
import type { DocumentInfo } from "../types";

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentInfo[] | null>(null); // null = loading
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const shown = documents?.filter((doc) =>
    doc.filename.toLowerCase().includes(search.trim().toLowerCase()),
  );

  function loadDocuments() {
    setError(null);
    getDocuments()
      .then(setDocuments)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load documents."));
  }

  useEffect(loadDocuments, []); // load once, when the page opens

  function removeFromList(documentId: string) {
    setDocuments((previous) => previous?.filter((doc) => doc.id !== documentId) ?? null);
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Your documents</h1>
        <Link
          to="/upload"
          className="button"
        >
          <Upload className="h-4 w-4" aria-hidden="true" /> Upload
        </Link>
      </div>

      {error && (
        <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}{" "}
          <button type="button" onClick={loadDocuments} className="font-medium underline">
            Try again
          </button>
        </p>
      )}
      {!error && !documents && <p className="text-slate-500">Loading…</p>}
      {documents?.length === 0 && (
        <p className="card p-12 text-center text-slate-500">
          No documents yet. Upload your first one to get started.
        </p>
      )}

      {documents && documents.length > 0 && (
        <div className="relative">
          <Search className="absolute top-3 left-4 h-5 w-5 text-slate-400" aria-hidden="true" />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            aria-label="Search by file name"
            placeholder="Search by file name…"
            className="input pl-12"
          />
        </div>
      )}
      {search && shown?.length === 0 && (
        <p className="text-center text-slate-500">No file name contains "{search}".</p>
      )}

      <ul className="space-y-3">
        {shown?.map((doc) => <DocumentCard key={doc.id} doc={doc} onDeleted={removeFromList} />)}
      </ul>
    </div>
  );
}
