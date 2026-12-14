const colors: Record<string, string> = {
  pdf: "bg-red-50 text-red-700",
  docx: "bg-blue-50 text-blue-700",
  txt: "bg-slate-100 text-slate-600",
  md: "bg-violet-50 text-violet-700",
};

/** A small coloured square with the file type, such as PDF. */
export default function FileIcon({ filename }: { filename: string }) {
  const type = filename.split(".").pop()!.toLowerCase();
  return (
    <span
      aria-hidden="true"
      className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-[11px] font-bold uppercase ${
        colors[type] ?? colors.txt
      }`}
    >
      {type}
    </span>
  );
}
