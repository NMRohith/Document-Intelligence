export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** plural(1, "page") -> "1 page", plural(3, "page") -> "3 pages" */
export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

/** Only PDFs have real pages. Other files are cut into numbered parts by the backend. */
export function pageWord(filename: string): string {
  return filename.toLowerCase().endsWith(".pdf") ? "page" : "part";
}
