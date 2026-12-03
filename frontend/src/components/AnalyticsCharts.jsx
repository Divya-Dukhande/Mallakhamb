const DEFAULT_COLORS = [
  "#BD4B20",
  "#2563EB",
  "#047857",
  "#D97706",
  "#7C3AED",
  "#DC2626",
  "#0F766E",
];

export function EmptyChartState({ message = "No matching records available for this selection." }) {
  return (
    <div className="flex min-h-[140px] items-center justify-center rounded-xl border border-dashed border-[#E5D7CE] bg-[#FFFAF6] p-4 text-center text-xs text-[#927B76]">
      {message}
    </div>
  );
}

export function HorizontalBarChart({ title, subtitle, data = [], emptyMessage }) {
  const nonZero = data.filter((d) => Number(d.count) > 0);
  const maxVal = nonZero.length > 0 ? Math.max(...nonZero.map((d) => Number(d.count))) : 0;

  return (
    <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
      <h3 className="text-sm font-extrabold text-[#572B2C]">{title}</h3>
      {subtitle && <p className="mt-0.5 text-[11px] text-[#927B76]">{subtitle}</p>}

      <div className="mt-4">
        {nonZero.length === 0 ? (
          <EmptyChartState message={emptyMessage} />
        ) : (
          <div className="space-y-3">
            {nonZero.map((item, idx) => {
              const pct = maxVal > 0 ? Math.max(6, Math.round((Number(item.count) / maxVal) * 100)) : 0;
              const color = DEFAULT_COLORS[idx % DEFAULT_COLORS.length];
              return (
                <div key={item.label}>
                  <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                    <span className="truncate font-semibold text-[#422522]">
                      {item.label}
                    </span>
                    <span className="shrink-0 font-extrabold text-[#572B2C]">
                      {item.count}
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#F4EBE5]">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${pct}%`, backgroundColor: color }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

export function DonutChartCard({ title, subtitle, data = [], emptyMessage }) {
  const nonZero = data.filter((d) => Number(d.count) > 0);
  const total = nonZero.reduce((sum, d) => sum + Number(d.count), 0);
  const radius = 44;
  const circumference = 2 * Math.PI * radius;

  const segments = nonZero.reduce((acc, item, idx) => {
    const frac = total > 0 ? Number(item.count) / total : 0;
    const prevOffset = acc.length > 0 ? acc[acc.length - 1].nextOffset : 0;
    const len = frac * circumference;
    acc.push({
      ...item,
      color: DEFAULT_COLORS[idx % DEFAULT_COLORS.length],
      dashArray: `${len} ${circumference - len}`,
      dashOffset: -prevOffset,
      nextOffset: prevOffset + len,
      pct: Math.round(frac * 100),
    });
    return acc;
  }, []);

  return (
    <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
      <h3 className="text-sm font-extrabold text-[#572B2C]">{title}</h3>
      {subtitle && <p className="mt-0.5 text-[11px] text-[#927B76]">{subtitle}</p>}

      <div className="mt-4">
        {total === 0 ? (
          <EmptyChartState message={emptyMessage} />
        ) : (
          <div className="flex flex-col items-center gap-4 sm:flex-row">
            <svg width="120" height="120" viewBox="0 0 120 120" className="shrink-0">
              <circle
                cx="60"
                cy="60"
                r={radius}
                fill="none"
                stroke="#F4EBE5"
                strokeWidth="16"
              />
              {segments.map((seg) => (
                <circle
                  key={seg.label}
                  cx="60"
                  cy="60"
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth="16"
                  strokeDasharray={seg.dashArray}
                  strokeDashoffset={seg.dashOffset}
                  transform="rotate(-90 60 60)"
                />
              ))}
              <text
                x="60"
                y="57"
                textAnchor="middle"
                className="fill-[#572B2C] text-lg font-extrabold"
              >
                {total}
              </text>
              <text
                x="60"
                y="72"
                textAnchor="middle"
                className="fill-[#927B76] text-[10px]"
              >
                Total
              </text>
            </svg>

            <div className="w-full space-y-2">
              {segments.map((seg) => (
                <div
                  key={seg.label}
                  className="flex items-center justify-between gap-2 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ backgroundColor: seg.color }}
                    />
                    <span className="truncate font-medium text-[#422522]">
                      {seg.label}
                    </span>
                  </div>
                  <span className="shrink-0 font-bold text-[#572B2C]">
                    {seg.count} ({seg.pct}%)
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
