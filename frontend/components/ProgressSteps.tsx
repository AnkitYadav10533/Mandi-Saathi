"use client";

// Shows the real steps the backend reported. `done` = number completed.
export function ProgressSteps({ steps, done }: { steps: string[]; done: number }) {
  if (!steps.length) return null;
  return (
    <ol className="space-y-2">
      {steps.map((label, i) => {
        const complete = i < done;
        const active = i === done;
        return (
          <li key={i} className="flex items-center gap-3 text-sm">
            <span
              className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                complete
                  ? "bg-brand-600 text-white"
                  : active
                  ? "bg-wheat text-brand-900 animate-pulse"
                  : "bg-brand-100 text-brand-700/50"
              }`}
            >
              {complete ? "✓" : i + 1}
            </span>
            <span className={complete || active ? "text-brand-900" : "text-brand-900/40"}>
              {label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
