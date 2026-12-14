import { ChevronDown, CircleCheck, Trash2, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { deleteDocument, getChunks, indexDocument } from "../api";
import type { Chunk, DocumentInfo } from "../types";
import DocumentImage from "./DocumentImage";
import FileIcon from "./FileIcon";
import { formatFileSize, pageWord, plural } from "../utils";

interface DocumentCardProps {
  doc: DocumentInfo;
  onDeleted: (documentId: string) => void;
}

/** One document in the list. Its chunks are loaded the first time it is opened. */
export default function DocumentCard({ doc, onDeleted }: DocumentCardProps) {
  const [isIndexed, setIsIndexed] = useState(doc.indexed);
  const [isIndexing, setIsIndexing] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [chunks, setChunks] = useState<Chunk[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function toggle() {
    setIsOpen(!isOpen);
    if (isOpen || chunks) return;
    setError(null);
    try {
      setChunks(await getChunks(doc.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the chunks.");
    }
  }

  async function makeSearchable() {
    setIsIndexing(true);
    setActionError(null);
    try {
      const updated = await indexDocument(doc.id);
      setIsIndexed(updated.indexed);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not index the document.");
    } finally {
      setIsIndexing(false);
    }
  }

  async function handleDelete() {
    const confirmed = window.confirm(
      `Delete "${doc.filename}"? This can't be undone.\n\n` +
        "Saved chats keep the passages they quoted from it. Use Clear chat to remove those.",
    );
    if (!confirmed) return;

    setIsDeleting(true);
    setActionError(null);
    try {
      await deleteDocument(doc.id);
      onDeleted(doc.id); // the page removes this card
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not delete the document.");
      setIsDeleting(false);
    }
  }

  return (
    <li className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 p-4">
        <div className="flex min-w-0 flex-1 basis-64 gap-4">
        <FileIcon filename={doc.filename} />
        <div className="min-w-0">
          <p className="truncate font-semibold">{doc.filename}</p>
          <p className="text-sm text-slate-500">
            {plural(doc.page_count, pageWord(doc.filename))} · {doc.image_count ? `${plural(doc.image_count, "picture")} · ` : ""}
            {formatFileSize(doc.size_bytes)} ·{" "}
            {new Date(doc.uploaded_at).toLocaleString()}
          </p>
          {isIndexed ? (
            <p className="mt-1 flex items-center gap-1 text-sm text-green-700">
              <CircleCheck className="h-4 w-4" aria-hidden="true" /> Searchable
            </p>
          ) : (
            <button
              type="button"
              onClick={makeSearchable}
              disabled={isIndexing || isDeleting}
              className="mt-1 text-sm font-medium text-amber-700 underline disabled:opacity-50"
            >
              {isIndexing ? "Indexing…" : "Not searchable yet. Make searchable"}
            </button>
          )}
          {doc.skipped_images > 0 && (
            <p className="mt-1 flex items-center gap-1 text-sm text-amber-700">
              <TriangleAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
              {plural(doc.skipped_images, "picture or scanned page", "pictures or scanned pages")}{" "}
              could not be read
            </p>
          )}
          {actionError && <p className="mt-1 text-sm text-red-700">{actionError}</p>}
        </div>
        </div>
        <div className="flex shrink-0 gap-1">
          <button
            type="button"
            onClick={toggle}
            aria-expanded={isOpen}
            className="flex items-center gap-1 rounded-lg px-3 py-2 text-sm font-medium text-brand-600 hover:bg-brand-50"
          >
            {isOpen ? "Hide content" : "View content"}
            <ChevronDown
              className={`h-4 w-4 transition ${isOpen ? "rotate-180" : ""}`}
              aria-hidden="true"
            />
          </button>
          <button
            type="button"
            onClick={handleDelete}
            disabled={isDeleting || isIndexing}
            className="flex items-center gap-1 rounded-lg px-3 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" /> {isDeleting ? "Deleting…" : "Delete"}
          </button>
        </div>
      </div>

      {isOpen && (
        <div className="max-h-96 space-y-3 overflow-y-auto border-t border-slate-200 bg-slate-50 p-4">
          {error && <p className="text-sm text-red-700">{error}</p>}
          {!error && !chunks && <p className="text-sm text-slate-500">Loading…</p>}
          {chunks?.map((chunk) => (
            <div key={chunk.index} className="rounded-lg border border-slate-200 bg-white p-3">
              <p className="mb-1 text-xs font-semibold text-brand-600">
                <span className="inline-block first-letter:uppercase">
                  {pageWord(doc.filename)} {chunk.page}
                </span>{" "}
                · Chunk {chunk.index + 1}
              </p>
              {typeof chunk.image === "number" && (
                <div className="my-2">
                  <DocumentImage documentId={doc.id} number={chunk.image} alt={chunk.text} />
                </div>
              )}
              <p className="text-sm break-words text-slate-700">{chunk.text}</p>
            </div>
          ))}
        </div>
      )}
    </li>
  );
}
