import { useEffect, useRef, useState, type ReactNode } from "react";
import { EmptyHouseDoodle, ErrorDoodle, HandshakeKeyDoodle } from "@/components/doodles";

const REDUCED = () =>
  typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Counts smoothly up (or down) to exact target value on mount or change. */
export function CountUp({
  value,
  format,
  duration = 560,
}: {
  value: number;
  format: (n: number) => string;
  duration?: number;
}) {
  const [shown, setShown] = useState(value);
  const fromRef = useRef(value);

  useEffect(() => {
    if (!Number.isFinite(value) || REDUCED()) {
      fromRef.current = value;
      setShown(value);
      return;
    }
    const startVal = fromRef.current === value ? 0 : fromRef.current;
    const start = performance.now();
    let raf = 0;
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setShown(startVal + (value - startVal) * eased);
      if (t < 1) {
        raf = requestAnimationFrame(step);
      } else {
        fromRef.current = value;
        setShown(value);
      }
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value, duration]);

  return <>{format(shown)}</>;
}

/** Reveals children smoothly on scroll using IntersectionObserver (transform + opacity only). */
export function ScrollReveal({
  children,
  className = "",
  delayMs = 0,
}: {
  children: ReactNode;
  className?: string;
  delayMs?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(() => REDUCED());

  useEffect(() => {
    if (visible) return;
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setVisible(true);
          io.disconnect();
        }
      },
      { threshold: 0.12 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [visible]);

  return (
    <div
      ref={ref}
      className={className}
      style={{
        opacity: visible ? 1 : 0,
        transform: visible ? "translate3d(0,0,0)" : "translate3d(0,14px,0)",
        transition: `opacity 520ms cubic-bezier(.2,.8,.2,1) ${delayMs}ms, transform 520ms cubic-bezier(.2,.8,.2,1) ${delayMs}ms`,
      }}
    >
      {children}
    </div>
  );
}

/** Circular animated progress/score SVG ring. */
export function RingGauge({
  value,
  max = 100,
  size = 96,
  stroke = 8,
  label,
  sub,
}: {
  value: number;
  max?: number;
  size?: number;
  stroke?: number;
  label: string;
  sub?: string;
}) {
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(1, value / max));
  const [draw, setDraw] = useState(() => REDUCED());
  useEffect(() => {
    if (REDUCED()) { setDraw(true); return; }
    const t = requestAnimationFrame(() => setDraw(true));
    return () => cancelAnimationFrame(t);
  }, [value]);

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        <defs>
          <linearGradient id="bz-ring-grad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#F59E0B" />
            <stop offset="100%" stopColor="#F97316" />
          </linearGradient>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#F0DCC0" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="url(#bz-ring-grad)"
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={draw ? circ * (1 - pct) : circ}
          style={{ transition: "stroke-dashoffset 680ms cubic-bezier(.2,.8,.2,1)" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="bz-num text-lg font-bold text-[#1E2A4A]">{label}</span>
        {sub && <span className="text-[10px] text-[#7A6650]">{sub}</span>}
      </div>
    </div>
  );
}

/** Warm hand-drawn SVG illustration for empty / error states. */
export function StateIllustration({
  kind,
  alt,
  className = "h-24 w-36",
}: {
  kind: "empty" | "handshake" | "error";
  alt: string;
  className?: string;
}) {
  return (
    <div role="img" aria-label={alt} className={`inline-flex items-center justify-center ${className}`}>
      {kind === "handshake" ? (
        <HandshakeKeyDoodle className="h-full w-full" />
      ) : kind === "error" ? (
        <ErrorDoodle className="h-full w-full" />
      ) : (
        <EmptyHouseDoodle className="h-full w-full" />
      )}
    </div>
  );
}
