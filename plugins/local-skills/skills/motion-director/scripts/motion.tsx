import React from "react";
export const clamp = (n: number) => Math.min(1, Math.max(0, n));
export const ramp = (f: number, start: number, len: number) =>
  clamp((f - start) / len);
export const rise = (f: number, start: number, len = 18) =>
  1 - (1 - ramp(f, start, len)) ** 4;
export const beat = (n: number, fps = 60, bpm = 128) =>
  Math.round((n * 60 * fps) / bpm);
export const pos = (
  left: number,
  top: number,
  width?: number,
  height?: number,
): React.CSSProperties => ({ position: "absolute", left, top, width, height });
export function MaskedTitle({
  children,
  f,
  size,
  delay = 0,
}: {
  children: string;
  f: number;
  size: number;
  delay?: number;
}) {
  return (
    <div
      style={{
        fontSize: size,
        letterSpacing: "-.046em",
        lineHeight: 1.14,
        whiteSpace: "pre",
        overflow: "hidden",
        fontWeight: 700,
      }}
    >
      {[...children].map((ch, i) => (
        <span
          key={i}
          style={{
            display: "inline-block",
            transform:
              "translateY(" + 112 * (1 - rise(f, delay + i * 1.1, 15)) + "%)",
          }}
        >
          {ch}
        </span>
      ))}
    </div>
  );
}
export function Wipe({ f, color }: { f: number; color: string }) {
  if (f < -9 || f >= 9) return null;
  const x = ramp(f, -9, 18);
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        background: color,
        transform: "translateX(" + (x * 2 - 1) * 100 + "%)",
      }}
    />
  );
}
