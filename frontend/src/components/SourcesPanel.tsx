import { useEffect, useRef } from "react";
import type { RetrievedChunk } from "../types";
import { pageWord } from "../utils";
import DocumentImage from "./DocumentImage";

interface SourcesPanelProps {
  chunks: RetrievedChunk[];
  /** The citation that was clicked. A new object each time, so clicking twice scrolls twice. */
  selected: { number: number } | null;
}

/** The documents an answer is based on. Each one opens to show the passages that were used. */
export default function SourcesPanel({ chunks, selected }: SourcesPanelProps) {
  const selectedRef = useRef<HTMLDivElement>(null);

  // One answer can use several passages of the same document, so list each document only once.
  const cited = chunks.filter((chunk) => chunk.cited);
  const documentIds = [...new Set(cited.map((chunk) => chunk.document_id))];

  // When a citation is clicked, open its document and scroll to the passage.
  useEffect(() => {
    const passage = selectedRef.current;
    if (!passage) return;
    passage.closest("details")!.open = true;
    passage.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [selected]);

  return (
    <section>
      <h2 className="font-semibold text-brand-900">Sources</h2>
      <p className="mt-1 mb-3 text-sm text-slate-500">
        {cited.length === 0
          ? "No source was used, because the answer wasn't found in your documents."
          : "The documents this answer is based on. Open one to read the passages used."}
      </p>

      <div className="space-y-2">
        {documentIds.map((documentId) => {
          const passages = cited.filter((chunk) => chunk.document_id === documentId);
          return (
            <details key={documentId} className="group card overflow-hidden">
              <summary className="flex cursor-pointer list-none items-start gap-2 p-3 text-sm [&::-webkit-details-marker]:hidden">
                <svg
                  viewBox="0 0 20 20"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  aria-hidden="true"
                  className="mt-0.5 h-4 w-4 shrink-0 text-slate-400 transition-transform group-open:rotate-90"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" d="m8 5 5 5-5 5" />
                </svg>
                <span className="min-w-0">
                  <span className="font-medium break-words">{passages[0].filename}</span>
                  <span className="mt-0.5 block text-slate-500">
                    {passages.length === 1 ? "1 passage used" : `${passages.length} passages used`}
                  </span>
                </span>
              </summary>

              {passages.map((passage) => {
                const isSelected = passage.number === selected?.number;
                return (
                  <div
                    key={passage.number}
                    ref={isSelected ? selectedRef : null}
                    className={`border-t border-slate-200 p-3 text-sm ${
                      isSelected ? "bg-brand-50" : ""
                    }`}
                  >
                    <p className="flex items-center gap-2 font-medium">
                      <span className="rounded bg-brand-100 px-1.5 text-xs leading-5 font-semibold text-brand-700">
                        {passage.number}
                      </span>
                      <span className="inline-block first-letter:uppercase">
                        {pageWord(passage.filename)} {passage.page}
                      </span>
                    </p>
                    {typeof passage.image === "number" && (
                      <div className="mt-2">
                        <DocumentImage
                          documentId={passage.document_id}
                          number={passage.image}
                          alt={passage.text}
                        />
                      </div>
                    )}
                    <p className="mt-1.5 leading-relaxed break-words text-slate-600">
                      {passage.text}
                    </p>
                  </div>
                );
              })}
            </details>
          );
        })}
      </div>
    </section>
  );
}
