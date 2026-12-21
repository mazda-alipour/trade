"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { Candle } from "@/lib/api";

const HEIGHT = 320;
const PAD = { top: 16, right: 62, bottom: 26, left: 10 };

export function CandleChart({ candles }: { candles: Candle[] }) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(560);
  const [hover, setHover] = useState<number | null>(null);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const update = () => setWidth(Math.max(280, Math.floor(el.getBoundingClientRect().width)));
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const view = useMemo(() => {
    if (candles.length === 0) return null;
    const lows = candles.map((c) => c.low);
    const highs = candles.map((c) => c.high);
    const rawMin = Math.min(...lows);
    const rawMax = Math.max(...highs);
    const span = rawMax - rawMin || rawMax * 0.01 || 1;
    const min = rawMin - span * 0.06;
    const max = rawMax + span * 0.06;
    const plotW = width - PAD.left - PAD.right;
    const plotH = HEIGHT - PAD.top - PAD.bottom;
    const step = plotW / candles.length;
    const bodyW = Math.max(1.5, Math.min(10, step * 0.62));
    const x = (i: number) => PAD.left + step * i + step / 2;
    const y = (price: number) => PAD.top + ((max - price) / (max - min)) * plotH;
    const gridPrices = Array.from({ length: 5 }, (_, i) => max - ((max - min) * i) / 4);
    const labelEvery = Math.max(1, Math.ceil(candles.length / 5));
    const xLabels = candles
      .map((c, i) => ({ i, label: new Date(c.ts).toLocaleDateString("fa-IR", { month: "short", day: "numeric" }) }))
      .filter(({ i }) => i % labelEvery === 0 && i < candles.length - 1)
      .slice(0, 5);
    return { min, max, plotW, plotH, step, bodyW, x, y, gridPrices, xLabels };
  }, [candles, width]);

  return (
    <div ref={wrapRef} className="sg-chart" dir="ltr" style={{ position: "relative" }}>
      {!view ? (
        <div className="sg-skeleton" style={{ width: "100%", height: "100%" }} aria-hidden="true" />
      ) : (
        <>
          <svg
            width={width}
            height={HEIGHT}
            viewBox={`0 0 ${width} ${HEIGHT}`}
            role="img"
            aria-label="نمودار شمعی قیمت"
            onMouseLeave={() => setHover(null)}
          >
            <defs>
              <linearGradient id="tf-chart-fade" x1="0" x2="0" y1="0" y2="1">
                <stop offset="0%" stopColor="var(--brand-1)" stopOpacity="0.10" />
                <stop offset="100%" stopColor="var(--brand-1)" stopOpacity="0" />
              </linearGradient>
            </defs>

            {view.gridPrices.map((price, i) => {
              const gy = view.y(price);
              return (
                <g key={i}>
                  <line
                    x1={PAD.left}
                    x2={width - PAD.right}
                    y1={gy}
                    y2={gy}
                    stroke="var(--grid)"
                    strokeDasharray="3 5"
                  />
                  <text
                    x={width - PAD.right + 8}
                    y={gy + 4}
                    fill="var(--text-muted)"
                    fontSize="10.5"
                    style={{ fontVariantNumeric: "tabular-nums" }}
                  >
                    {price >= 100000 ? Math.round(price).toLocaleString("en-US") : price.toFixed(price < 10 ? 2 : 0)}
                  </text>
                </g>
              );
            })}

            {candles.map((c, i) => {
              const up = c.close >= c.open;
              const color = up ? "var(--success)" : "var(--danger)";
              const cx = view.x(i);
              const top = view.y(Math.max(c.open, c.close));
              const bottom = view.y(Math.min(c.open, c.close));
              const bodyH = Math.max(1.2, bottom - top);
              const dim = hover !== null && hover !== i;
              return (
                <g key={c.ts} opacity={dim ? 0.55 : 1}>
                  <line x1={cx} x2={cx} y1={view.y(c.high)} y2={view.y(c.low)} stroke={color} strokeWidth="1" />
                  <rect
                    x={cx - view.bodyW / 2}
                    y={top}
                    width={view.bodyW}
                    height={bodyH}
                    rx={Math.min(1.5, view.bodyW / 3)}
                    fill={up ? "color-mix(in srgb, var(--success) 82%, transparent)" : "color-mix(in srgb, var(--danger) 82%, transparent)"}
                    stroke={color}
                    strokeWidth="0.6"
                  />
                  <rect
                    x={PAD.left + view.step * i}
                    y={PAD.top}
                    width={view.step}
                    height={view.plotH}
                    fill="transparent"
                    onMouseEnter={() => setHover(i)}
                  />
                </g>
              );
            })}

            {view.xLabels.map(({ i, label }) => (
              <text
                key={i}
                x={view.x(i)}
                y={HEIGHT - 8}
                textAnchor="middle"
                fill="var(--text-muted)"
                fontSize="10.5"
              >
                {label}
              </text>
            ))}

            {hover !== null && candles[hover] && (
              <g pointerEvents="none">
                <line
                  x1={view.x(hover)}
                  x2={view.x(hover)}
                  y1={PAD.top}
                  y2={PAD.top + view.plotH}
                  stroke="var(--ring)"
                  strokeDasharray="3 4"
                />
                <line
                  x1={PAD.left}
                  x2={width - PAD.right}
                  y1={view.y(candles[hover].close)}
                  y2={view.y(candles[hover].close)}
                  stroke="var(--ring)"
                  strokeDasharray="3 4"
                />
              </g>
            )}
          </svg>

          {hover !== null && candles[hover] && (
            <div
              className="sg-glass sg-glass--strong"
              style={{
                position: "absolute",
                top: 12,
                left: Math.min(width - 190, Math.max(8, view.x(hover) + 10)),
                padding: "8px 12px",
                borderRadius: "var(--radius-sm)",
                fontSize: "var(--text-xs)",
                color: "var(--text)",
                background: "var(--glass-bg-strong)",
                border: "1px solid var(--glass-border)",
                boxShadow: "var(--glass-highlight), var(--shadow-sm)",
                pointerEvents: "none",
                whiteSpace: "nowrap",
                fontVariantNumeric: "tabular-nums",
                zIndex: 2,
              }}
            >
              <div style={{ fontWeight: 700 }}>
                {new Date(candles[hover].ts).toLocaleDateString("fa-IR")}
              </div>
              <div>O {candles[hover].open.toLocaleString("en-US", { maximumFractionDigits: 2 })}</div>
              <div>H {candles[hover].high.toLocaleString("en-US", { maximumFractionDigits: 2 })}</div>
              <div>L {candles[hover].low.toLocaleString("en-US", { maximumFractionDigits: 2 })}</div>
              <div>C {candles[hover].close.toLocaleString("en-US", { maximumFractionDigits: 2 })}</div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
