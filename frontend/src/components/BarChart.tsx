interface BarChartProps {
  /** Lines written by Gemini: "title: Sales" and then one "Name: 120" per bar. */
  source: string;
}

export default function BarChart({ source }: BarChartProps) {
  const { title, bars } = readChart(source);
  if (bars.length === 0) return <p className="whitespace-pre-wrap">{source}</p>;

  const largest = Math.max(...bars.map((bar) => Math.abs(bar.value)), Number.MIN_VALUE);
  return (
    <figure className="my-4 rounded-xl border border-slate-200 p-4">
      {title && <figcaption className="mb-3 text-sm font-semibold text-slate-900">{title}</figcaption>}
      <dl className="grid grid-cols-[minmax(0,auto)_1fr] items-center gap-x-3 gap-y-2 text-sm">
        {bars.map((bar, index) => (
          <div key={index} className="group contents" title={`${bar.name}: ${bar.label}`}>
            <dt className="text-slate-600">{bar.name}</dt>
            <dd className="flex items-center gap-2 border-l border-slate-300">
              <span
                className={`h-5 rounded-r transition group-hover:opacity-80 ${
                  bar.value < 0 ? "bg-slate-400" : "bg-brand-500"
                }`}
                // At most 80%, which leaves space for the number after the bar.
                style={{ width: `${(Math.abs(bar.value) / largest) * 80}%` }}
              />
              <span className="font-medium whitespace-nowrap text-slate-900">{bar.label}</span>
            </dd>
          </div>
        ))}
      </dl>
    </figure>
  );
}

function readChart(source: string) {
  let title = "";
  const bars: { name: string; label: string; value: number }[] = [];
  for (const line of source.split("\n")) {
    const colon = line.lastIndexOf(":");
    if (colon === -1) continue;
    const name = line.slice(0, colon).trim();
    const label = line.slice(colon + 1).trim();
    const value = parseFloat(label.replace(/[^\d.-]/g, "")); // "1,400 euros" -> 1400
    if (/^title\b/i.test(line)) title = line.slice(line.indexOf(":") + 1).trim();
    else if (Number.isFinite(value)) bars.push({ name, label, value });
  }
  return { title, bars };
}
