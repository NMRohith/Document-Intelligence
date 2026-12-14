import { useEffect, useState } from "react";
import { getImage } from "../api";

interface DocumentImageProps {
  documentId: string;
  number: number;
  alt: string;
}

/** A picture from a document. Click it to open it in full size. */
export default function DocumentImage({ documentId, number, alt }: DocumentImageProps) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let isShown = true;
    let objectUrl: string | null = null;
    getImage(documentId, number)
      .then((image) => {
        if (!isShown) return;
        objectUrl = URL.createObjectURL(image); // a temporary address for the downloaded picture
        setUrl(objectUrl);
      })
      .catch(() => isShown && setFailed(true));
    return () => {
      isShown = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl); // free the memory
    };
  }, [documentId, number]);

  if (failed) return <p className="text-sm text-slate-500">This picture is no longer available.</p>;
  if (!url) return <div className="h-40 animate-pulse rounded-xl bg-slate-100" />;
  return (
    <a href={url} target="_blank" rel="noreferrer" title="Open in full size">
      <img src={url} alt={alt} className="max-h-96 rounded-xl border border-slate-200 bg-white" />
    </a>
  );
}
