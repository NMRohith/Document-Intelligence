import { authHeader } from "./firebase";
import type { ChatResponse, Chunk, DocumentInfo, Me, Person, Profile } from "./types";

export const MAX_UPLOAD_SIZE_MB = 20; // keep in sync with MAX_UPLOAD_SIZE_MB on the backend

// Keep in sync with SIGNATURES in backend/app/services/storage.py
export const FILE_TYPES = [".pdf", ".docx", ".txt", ".md"];

export class ApiError extends Error {}

/**
 * Upload a document to the backend.
 *
 * Uses XMLHttpRequest instead of fetch() because fetch cannot report upload progress.
 */
export async function uploadDocument(
  file: File,
  onProgress?: (percent: number) => void,
): Promise<DocumentInfo> {
  const headers = await authHeader();
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("file", file);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/documents/upload");
    for (const [name, value] of Object.entries(headers)) xhr.setRequestHeader(name, value);
    xhr.responseType = "json";

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(xhr.response as DocumentInfo);
      } else {
        reject(new ApiError(errorMessage(xhr.response) ?? `Upload failed (HTTP ${xhr.status}).`));
      }
    };

    xhr.onerror = () => {
      reject(new ApiError("Could not reach the server. Check your connection and try again."));
    };

    xhr.send(formData);
  });
}

export function getDocuments(): Promise<DocumentInfo[]> {
  return getJson("/api/documents");
}

export function getChunks(documentId: string): Promise<Chunk[]> {
  return getJson(`/api/documents/${documentId}/chunks`);
}

/** Make a document searchable (used when indexing failed or never ran). */
export function indexDocument(documentId: string): Promise<DocumentInfo> {
  return getJson(`/api/documents/${documentId}/index`, { method: "POST" });
}

export function deleteDocument(documentId: string): Promise<null> {
  return getJson(`/api/documents/${documentId}`, { method: "DELETE" });
}

/** Download a picture. An <img> tag can't do this itself: it can't send the sign-in token. */
export async function getImage(documentId: string, number: number): Promise<Blob> {
  const url = `/api/documents/${documentId}/images/${number}`;
  const response = await fetch(url, { headers: await authHeader() });
  if (!response.ok) throw new ApiError("This picture is no longer available.");
  return response.blob();
}

export function askQuestion(question: string): Promise<ChatResponse> {
  return getJson("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
}

export function getMe(): Promise<Me> {
  return getJson("/api/me");
}

export function saveProfile(profile: Profile): Promise<Me> {
  return getJson("/api/me", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(profile),
  });
}

/** Everyone who uses the app. The backend only answers the owner. */
export function getUsers(): Promise<Person[]> {
  return getJson("/api/users");
}

async function getJson<T>(url: string, options?: RequestInit): Promise<T> {
  const headers = { ...options?.headers, ...(await authHeader()) };
  const response = await fetch(url, { ...options, headers }).catch(() => null);
  if (!response) throw new ApiError("Could not reach the server.");

  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      errorMessage(body) ?? `Request failed (HTTP ${response.status}). Please try again in a minute.`,
    );
  }
  return body as T;
}

// FastAPI returns errors as {"detail": "message"}.
function errorMessage(body: unknown): string | null {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
  }
  return null;
}
