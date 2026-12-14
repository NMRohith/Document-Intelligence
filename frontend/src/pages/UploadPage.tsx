import { useState } from "react";
import { Link } from "react-router";
import { FILE_TYPES, MAX_UPLOAD_SIZE_MB, uploadDocument } from "../api";
import FileDropzone from "../components/FileDropzone";
import type { DocumentInfo } from "../types";
import { formatFileSize, pageWord, plural } from "../utils";

type Status = "idle" | "uploading" | "success" | "error";

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [uploaded, setUploaded] = useState<DocumentInfo[]>([]);

  function selectFile(selected: File) {
    setError(null);
    setStatus("idle");
    // Quick checks in the browser; the backend checks again.
    if (!FILE_TYPES.some((type) => selected.name.toLowerCase().endsWith(type))) {
      setError("Only PDF, Word (.docx), .txt and .md files are allowed.");
      return;
    }
    if (selected.size > MAX_UPLOAD_SIZE_MB * 1024 * 1024) {
      setError(`File is too large. The limit is ${MAX_UPLOAD_SIZE_MB} MB.`);
      return;
    }
    setFile(selected);
  }

  async function handleUpload() {
    if (!file) return;
    setStatus("uploading");
    setProgress(0);
    setError(null);
    try {
      const doc = await uploadDocument(file, setProgress);
      setUploaded((previous) => [doc, ...previous]);
      setStatus("success");
      setFile(null);
    } catch (err) {
      setStatus("error");
      setError(err instanceof Error ? err.message : "Upload failed.");
    }
  }

  const isUploading = status === "uploading";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Upload a document</h1>
        <p className="mt-1 text-slate-600">Up to {MAX_UPLOAD_SIZE_MB} MB per file. Tables, pictures and scanned pages are read too.</p>
      </div>

      <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
        Please don't upload private or confidential documents. Google's Gemini reads them to
        answer your questions, and on its free plan Google may use them to improve its products.
      </p>

      <FileDropzone onFileSelected={selectFile} disabled={isUploading} />

      {file && (
        <div className="flex items-center justify-between card p-4">
          <div className="min-w-0">
            <p className="truncate font-medium">{file.name}</p>
            <p className="text-sm text-slate-500">{formatFileSize(file.size)}</p>
          </div>
          <div className="flex shrink-0 gap-2">
            <button
              type="button"
              onClick={() => setFile(null)}
              disabled={isUploading}
              className="rounded-lg px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 disabled:opacity-50"
            >
              Remove
            </button>
            <button
              type="button"
              onClick={handleUpload}
              disabled={isUploading}
              className="button"
            >
              {!isUploading ? "Upload" : progress < 100 ? "Uploading…" : "Reading…"}
            </button>
          </div>
        </div>
      )}

      {isUploading && (
        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full bg-brand-600 transition-all" style={{ width: `${progress}%` }} />
        </div>
      )}

      {isUploading && progress === 100 && (
        <p className="text-sm text-slate-500">
          Reading your document. This can take up to a minute if it has many pictures.
        </p>
      )}

      {error && (
        <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
      )}

      {status === "success" && (
        <p className="rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-700">
          Upload complete: {plural(uploaded[0]?.page_count ?? 0, pageWord(uploaded[0]?.filename ?? ""))} read
          {uploaded[0]?.image_count ? `, ${plural(uploaded[0].image_count, "picture")} found` : ""}.{" "}
          {uploaded[0]?.indexed
            ? "It is now searchable."
            : "It could not be made searchable yet; you can retry from the Documents page."}{" "}
          <Link to="/documents" className="font-medium underline">
            View documents
          </Link>
        </p>
      )}

      {status === "success" && uploaded[0]?.skipped_images > 0 && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          {plural(uploaded[0].skipped_images, "picture or scanned page", "pictures or scanned pages")}{" "}
          could not be read, so answers may miss what is in them. The limit is 20 per document.
          If yours has fewer, delete it and upload it again in a minute.
        </p>
      )}

      {uploaded.length > 0 && (
        <section>
          <h2 className="mb-2 font-semibold">Uploaded this session</h2>
          <ul className="divide-y divide-slate-200 card">
            {uploaded.map((doc) => (
              <li key={doc.id} className="flex items-center justify-between p-4 text-sm">
                <span className="truncate font-medium">{doc.filename}</span>
                <span className="shrink-0 text-slate-500">
                  {formatFileSize(doc.size_bytes)} ·{" "}
                  {new Date(doc.uploaded_at).toLocaleTimeString()}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
