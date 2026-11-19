import { useState } from "react";

import type { Day } from "../stats";

// A Channel's Reach per day: the last 28 days in the Channel's colour, the 28 days before
// them in a lighter tint, so the comparison in the trend can be seen. One series, named by
// the heading above it; hover or focus a day for its number; the table holds them all.

const WINDOW = 28;
const HEIGHT = 120;
const BAR = 8; // drawing units; the chart scales to its width
const GAP = 2;

export function shortDay(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

// A column with a 4-unit rounded top, square at the baseline.
function column(x: number, height: number): string {
  const r = Math.min(4, height, BAR / 2);
  const top = HEIGHT - height;
  return `M${x},${HEIGHT}V${top + r}Q${x},${top} ${x + r},${top}H${x + BAR - r}Q${x + BAR},${top} ${x + BAR},${top + r}V${HEIGHT}Z`;
}

export function DailyChart({ days, unit, label }: { days: Day[]; unit: string; label: string }) {
  const shown = days.slice(-WINDOW * 2);
  const [active, setActive] = useState<number | null>(null);
  if (shown.length === 0) {
    return null;
  }
  const max = Math.max(1, ...shown.map((d) => d.reach));
  const width = shown.length * (BAR + GAP) - GAP;
  const recentFrom = Math.max(0, shown.length - WINDOW);
  const pick = shown[active ?? -1];

  return (
    <figure className="daily-chart">
      <div className="daily-chart-plot">
        <svg
          viewBox={`0 0 ${width} ${HEIGHT}`}
          preserveAspectRatio="none"
          role="img"
          aria-label={`${label}, ${shortDay(shown[0]!.day)} to ${shortDay(shown[shown.length - 1]!.day)}. The table below lists every day.`}
          onPointerLeave={() => setActive(null)}
        >
          <line className="daily-chart-base" x1={0} x2={width} y1={HEIGHT} y2={HEIGHT} />
          {shown.map((d, i) => {
            const x = i * (BAR + GAP);
            const height = d.reach === 0 ? 0 : Math.max(2, (d.reach / max) * (HEIGHT - 6));
            return (
              <g key={d.day} onPointerEnter={() => setActive(i)}>
                {/* The hit area is the whole column, wider than the bar. */}
                <rect x={x - GAP / 2} y={0} width={BAR + GAP} height={HEIGHT} fill="transparent" />
                {height > 0 ? (
                  <path
                    d={column(x, height)}
                    className={i >= recentFrom ? "daily-bar" : "daily-bar daily-bar-before"}
                    data-active={active === i ? "" : undefined}
                  />
                ) : null}
              </g>
            );
          })}
        </svg>
        {pick ? (
          <div
            className="daily-chart-tip"
            role="status"
            style={{ left: `${((active! + 0.5) * (BAR + GAP) * 100) / width}%` }}
          >
            <span className="daily-chart-tip-value">
              <strong>{pick.reach.toLocaleString()}</strong> {unit}
            </span>
            <span>{shortDay(pick.day)}</span>
          </div>
        ) : null}
      </div>
      <figcaption className="daily-chart-axis">
        <span>{shortDay(shown[0]!.day)}</span>
        {recentFrom > 0 ? (
          <span className="daily-chart-key">
            <span className="key-before" aria-hidden="true" /> 28 days before
            <span className="key-recent" aria-hidden="true" /> Last 28 days
          </span>
        ) : null}
        <span>{shortDay(shown[shown.length - 1]!.day)}</span>
      </figcaption>
      <details className="daily-chart-table">
        <summary>The numbers by day</summary>
        <table className="data-table">
          <thead>
            <tr>
              <th scope="col">Day</th>
              <th scope="col">{unit.charAt(0).toUpperCase() + unit.slice(1)}</th>
            </tr>
          </thead>
          <tbody>
            {[...shown].reverse().map((d) => (
              <tr key={d.day}>
                <td>{shortDay(d.day)}</td>
                <td data-label={unit}>{d.reach.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
