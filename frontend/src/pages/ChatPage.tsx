import { ArrowUp, MessageSquareText, Trash2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation } from "react-router";
import { askQuestion } from "../api";
import AnswerPanel from "../components/AnswerPanel";
import SourcesPanel from "../components/SourcesPanel";
import { clearHistory, loadHistory, saveHistory, type Exchange } from "../history";

const ideas = [
  "Summarize my document",
  "What are the key points?",
  "Compare the options in a table",
  "Create a chart of the numbers",
];

export default function ChatPage({ userId }: { userId: string }) {
  const [exchanges, setExchanges] = useState<Exchange[]>(() => loadHistory(userId));
  // The home page can send a question along, ready to be asked.
  const { state } = useLocation() as { state: { question?: string } | null };
  const [question, setQuestion] = useState(state?.question ?? "");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Which answer the right-hand panel describes, and which citation was clicked in it.
  const [selectedId, setSelectedId] = useState<number | null>(exchanges.at(-1)?.id ?? null);
  const [citation, setCitation] = useState<{ number: number } | null>(null);
  const selected = exchanges.find((exchange) => exchange.id === selectedId);

  // While waiting, show the end of the chat. When the answer arrives, show it from its start.
  const bottomRef = useRef<HTMLDivElement>(null);
  const latestRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (pendingQuestion || error) bottomRef.current?.scrollIntoView({ block: "nearest" });
    else latestRef.current?.scrollIntoView({ block: "start" });
  }, [exchanges, pendingQuestion, error]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const asked = question.trim();
    if (!asked || pendingQuestion) return;

    setQuestion("");
    setError(null);
    setPendingQuestion(asked);
    try {
      const response = await askQuestion(asked);
      const id = Date.now();
      // Saved straight away, so the answer is kept even if the user has left this page.
      const updated = [...loadHistory(userId), { id, question: asked, response }];
      setExchanges(saveHistory(userId, updated));
      showSources(id, null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not get an answer.");
      setQuestion(asked); // put it back, so it can be sent again
    } finally {
      setPendingQuestion(null);
    }
  }

  function handleClear() {
    if (!window.confirm("Clear the whole conversation? This can't be undone.")) return;
    clearHistory(userId);
    setExchanges([]);
    setSelectedId(null);
    setError(null);
  }

  function showSources(exchangeId: number, chunkNumber: number | null) {
    setSelectedId(exchangeId);
    setCitation(chunkNumber === null ? null : { number: chunkNumber });
  }

  return (
    <div className="grid gap-6 lg:h-[calc(100vh-4rem)] lg:grid-cols-[minmax(0,1fr)_22rem]">
      <section className="flex min-h-[70vh] min-w-0 flex-col lg:min-h-0">
        <div className="mb-4 flex items-center justify-between">
          <h1 className="text-2xl font-bold">Ask your documents</h1>
          {exchanges.length > 0 && (
            <button
              type="button"
              onClick={handleClear}
              disabled={pendingQuestion !== null}
              className="flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-200/60 disabled:opacity-50"
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" /> Clear chat
            </button>
          )}
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto pr-1" aria-live="polite">
          {exchanges.length === 0 && !pendingQuestion && !error && (
            <div className="flex h-full flex-col items-center justify-center p-6 text-center">
              <span className="rounded-2xl bg-brand-100 p-4 text-brand-600">
                <MessageSquareText className="h-8 w-8" aria-hidden="true" />
              </span>
              <h2 className="mt-4 text-xl font-semibold">Ask anything about your documents</h2>
              <p className="mt-1 max-w-md text-sm text-slate-500">
                Each question is answered on its own, so include all the details it needs.
              </p>
              <div className="mt-6 flex max-w-lg flex-wrap justify-center gap-2">
                {ideas.map((idea) => (
                  <button
                    key={idea}
                    type="button"
                    onClick={() => setQuestion(idea)}
                    className="rounded-full border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700 transition hover:border-brand-400 hover:text-brand-700"
                  >
                    {idea}
                  </button>
                ))}
              </div>
            </div>
          )}

          {exchanges.map((exchange) => (
            <div
              key={exchange.id}
              ref={exchange === exchanges.at(-1) ? latestRef : null}
              className="space-y-2"
            >
              <QuestionBubble text={exchange.question} />
              <AnswerPanel
                response={exchange.response}
                onCitationClick={(number) => showSources(exchange.id, number)}
              />
              {exchange.id === selectedId ? (
                <p className="text-sm text-slate-500">Showing sources for this answer</p>
              ) : (
                <button
                  type="button"
                  onClick={() => showSources(exchange.id, null)}
                  className="text-sm font-medium text-brand-600 hover:underline"
                >
                  Show sources
                </button>
              )}
            </div>
          ))}

          {pendingQuestion && (
            <div className="space-y-2">
              <QuestionBubble text={pendingQuestion} />
              <p className="animate-pulse text-slate-500">Searching your documents…</p>
            </div>
          )}
          {error && (
            <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {error}
            </p>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={handleSubmit}
          className="card mt-4 flex items-center gap-2 p-2 focus-within:border-brand-500 focus-within:ring-4 focus-within:ring-brand-100"
        >
          <input
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={1000}
            aria-label="Your question"
            placeholder="Ask a question…"
            className="min-w-0 flex-1 bg-transparent px-3 py-2 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!question.trim() || pendingQuestion !== null}
            className="button px-4"
          >
            Ask <ArrowUp className="h-4 w-4" aria-hidden="true" />
          </button>
        </form>
      </section>

      <aside className="min-w-0 overflow-y-auto lg:border-l lg:border-slate-200 lg:pl-6">
        {selected ? (
          // The key resets the panel (e.g. opened chunks) when another answer is selected.
          <SourcesPanel key={selected.id} chunks={selected.response.chunks} selected={citation} />
        ) : (
          <p className="text-sm text-slate-500">
            The sources for an answer will appear here.
          </p>
        )}
      </aside>
    </div>
  );
}

function QuestionBubble({ text }: { text: string }) {
  return (
    <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-brand-600 px-4 py-2 break-words text-white">
      {text}
    </p>
  );
}
