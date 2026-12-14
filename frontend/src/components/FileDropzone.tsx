import { useRef, useState, type DragEvent } from "react";
import { FILE_TYPES } from "../api";

interface FileDropzoneProps {
  onFileSelected: (file: File) => void;
  disabled?: boolean;
}

/** A box you can click to choose a document, or drag one onto. */
export default function FileDropzone({ onFileSelected, disabled = false }: FileDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    if (disabled) return;
    const file = event.dataTransfer.files[0];
    if (file) onFileSelected(file);
  }

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={() => !disabled && inputRef.current?.click()}
      onKeyDown={(event) => {
        if ((event.key === "Enter" || event.key === " ") && !disabled) inputRef.current?.click();
      }}
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={handleDrop}
      className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-16 text-center transition ${
        disabled
          ? "cursor-not-allowed border-slate-200 bg-slate-100 opacity-60"
          : isDragging
            ? "cursor-pointer border-brand-500 bg-brand-50"
            : "cursor-pointer border-slate-300 bg-white hover:border-brand-400 hover:bg-slate-50"
      }`}
    >
      <svg className="mb-4 h-14 w-14 rounded-2xl bg-brand-50 p-3 text-brand-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5} aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5m-13.5-9L12 3m0 0 4.5 4.5M12 3v13.5" />
      </svg>
      <p className="font-semibold">Drag a document here, or click to choose one</p>
      <p className="mt-1 text-sm text-slate-500">PDF, Word (.docx), text (.txt) or Markdown (.md)</p>
      <input
        ref={inputRef}
        type="file"
        accept={FILE_TYPES.join(",")}
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onFileSelected(file);
          event.target.value = ""; // allow choosing the same file again
        }}
      />
    </div>
  );
}
