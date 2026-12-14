// These mirror the classes in backend/app/schemas.py

export interface DocumentInfo {
  id: string;
  filename: string;
  size_bytes: number;
  uploaded_at: string;
  page_count: number;
  chunk_count: number;
  image_count: number; // pictures that can be searched and shown
  skipped_images: number; // pictures or scanned pages that could not be read
  indexed: boolean; // true once the document can be searched
}

export interface Chunk {
  index: number;
  page: number;
  text: string;
  image: number | null; // set when `text` describes a picture
}

export interface RetrievedChunk {
  number: number; // what [1], [2], ... in the answer refer to
  document_id: string;
  filename: string;
  page: number;
  chunk_index: number;
  text: string;
  image?: number | null; // missing in chats saved before pictures were supported
  score: number;
  relevant: boolean; // scored high enough to be given to Gemini
  cited: boolean; // used in the answer
}

export interface ChatResponse {
  answer: string;
  found: boolean; // false when the documents don't contain the answer
  chunks: RetrievedChunk[];
}

export interface Profile {
  name: string;
  birth_date: string; // "1995-06-15"
  profession: string;
}

/** The signed-in user. */
export interface Me {
  profile: Profile | null; // null until it has been filled in
  is_owner: boolean;
  questions_left: number; // today
}

/** A user, as shown to the owner of the app. */
export interface Person {
  name: string;
  email: string;
  age: number;
  profession: string;
  sign_in_method: string;
  joined_at: string;
  last_seen_at: string;
  document_count: number;
  questions_today: number;
  questions_total: number;
}
