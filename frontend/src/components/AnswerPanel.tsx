import { Check, Copy, SearchX } from "lucide-react";
import { useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm"; // adds tables to Markdown
import type { ChatResponse } from "../types";
import { pageWord } from "../utils";
import BarChart from "./BarChart";
import DocumentImage from "./DocumentImage";

interface AnswerPanelProps {
  response: ChatResponse;
  onCitationClick: (chunkNumber: number) => void;
}

/** The formatted answer, with citations like [1] shown as small links that open the source. */
export default function AnswerPanel({ response, onCitationClick }: AnswerPanelProps) {
  if (!response.found) {
    return (
      <div className="flex gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-amber-900">
        <SearchX className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
        <div>
          <p>{response.answer}</p>
          <p className="mt-1 text-sm text-amber-800">
            Try adding more detail, or check that the right document is uploaded.
          </p>
        </div>
      </div>
    );
  }

  const cited = response.chunks.filter((chunk) => chunk.cited);
  const citedNumbers = cited.map((chunk) => chunk.number);

  return (
    <div className="card p-5">
      <div className="answer">
        <Markdown
          remarkPlugins={[remarkGfm]}
          disallowedElements={["img"]} // an answer must never load anything from the internet
          components={{
            // Gemini writes a chart as a ```chart block. Everything else in a block stays text.
            pre: ({ children }) => <>{children}</>,
            code: ({ className, children }) =>
              className === "language-chart" ? (
                <BarChart source={String(children)} />
              ) : (
                <code className="whitespace-pre-wrap">{children}</code>
              ),
            table: ({ children }) => (
              <div className="my-4 overflow-x-auto rounded-xl border border-slate-200">
                <table>{children}</table>
              </div>
            ),
            // The only links we show are our own citations. Any other link becomes plain text.
            a: ({ href, children }) => {
              const number = Number(href?.replace("#source-", ""));
              if (!citedNumbers.includes(number)) return <>{children}</>;
              return (
                <a
                  href={href}
                  onClick={(event) => {
                    event.preventDefault(); // stay on this page and open the source instead
                    onCitationClick(number);
                  }}
                  aria-label={`Show source ${number}`}
                  className="mx-0.5 rounded bg-brand-100 px-1.5 py-0.5 text-xs font-semibold text-brand-700 hover:bg-brand-200"
                >
                  {number}
                </a>
              );
            },
          }}
        >
          {linkCitations(response.answer, citedNumbers)}
        </Markdown>
      </div>

      {cited.map(
        (chunk) =>
          typeof chunk.image === "number" && (
            <figure key={chunk.number} className="mt-4">
              <DocumentImage
                documentId={chunk.document_id}
                number={chunk.image}
                alt={chunk.text}
              />
              <figcaption className="mt-1.5 text-xs text-slate-500">
                From {chunk.filename}, {pageWord(chunk.filename)} {chunk.page}
              </figcaption>
            </figure>
          ),
      )}
      <CopyButton text={response.answer.replace(/\s*\[\d+(?:\s*,\s*\d+)*\]/g, "")} />
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  const Icon = copied ? Check : Copy;
  return (
    <button
      type="button"
      onClick={copy}
      className="mt-4 flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-brand-600"
    >
      <Icon className="h-4 w-4" aria-hidden="true" /> {copied ? "Copied" : "Copy answer"}
    </button>
  );
}

/** Turn citations into Markdown links: "Yes [1, 2]" -> "Yes [1](#source-1)[2](#source-2)" */
function linkCitations(answer: string, citedNumbers: number[]): string {
  return answer.replace(/\[(\d+(?:\s*,\s*\d+)*)\]/g, (original, list: string) => {
    const numbers = list.split(",").map(Number).filter((number) => citedNumbers.includes(number));
    if (numbers.length === 0) return original;
    return numbers.map((number) => `[${number}](#source-${number})`).join("");
  });
}
