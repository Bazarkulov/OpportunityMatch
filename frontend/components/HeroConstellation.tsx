"use client";
import { useEffect, useRef } from "react";

type Dot = { x: number; y: number; vx: number; vy: number; r: number; c: number };
type Ripple = { x: number; y: number; age: number };

const LINK = 120;       // dots closer than this are joined by a line
const PUSH = 150;       // the pointer pushes dots within this distance
const MAX_SPEED = 1.6;

/**
 * Animated background for the Home hero: drifting dots in the theme colors that link up when close,
 * move away from the pointer and burst outward on a click. It fills its parent, which should be
 * `position: relative`. Paused while off screen or in a hidden tab; one still frame for reduced motion.
 */
export default function HeroConstellation({ tone = "theme" }: { tone?: "theme" | "night" }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const host = canvas?.parentElement;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !host || !ctx) return;

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let colors: string[] = [];
    let dark = false;
    const readTheme = () => {
      const css = getComputedStyle(document.documentElement);
      // "night" is for an always-dark background such as the login page: light dots in both themes.
      colors = tone === "night"
        ? ["#c9c2ff", "#ffb29e", "#ffffff"]
        : [css.getPropertyValue("--primary-bright").trim(), css.getPropertyValue("--accent").trim(), "#a35cf0"];
      dark = tone === "night" || document.documentElement.dataset.theme === "dark";
    };
    readTheme();

    let width = 0, height = 0;
    let dots: Dot[] = [];
    const ripples: Ripple[] = [];
    const pointer = { x: -9999, y: -9999, active: false };

    const resize = () => {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      width = host.clientWidth;
      height = host.clientHeight;
      canvas.width = width * ratio;
      canvas.height = height * ratio;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      const count = Math.min(90, Math.round((width * height) / 7000));
      dots = Array.from({ length: count }, () => ({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.5,
        vy: (Math.random() - 0.5) * 0.5,
        r: 1.2 + Math.random() * 1.8,
        c: Math.floor(Math.random() * 3),
      }));
    };

    const draw = () => {
      ctx.clearRect(0, 0, width, height);
      // Lines between close dots, then between the pointer and the dots near it.
      ctx.lineWidth = 1;
      for (let i = 0; i < dots.length; i++) {
        for (let j = i + 1; j < dots.length; j++) {
          const a = dots[i], b = dots[j];
          const d = Math.hypot(a.x - b.x, a.y - b.y);
          if (d < LINK) {
            ctx.strokeStyle = colors[a.c];
            ctx.globalAlpha = (1 - d / LINK) * (dark ? 0.35 : 0.28);
            ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
          }
        }
        if (pointer.active) {
          const a = dots[i];
          const d = Math.hypot(a.x - pointer.x, a.y - pointer.y);
          if (d < PUSH * 1.3) {
            ctx.strokeStyle = colors[a.c];
            ctx.globalAlpha = (1 - d / (PUSH * 1.3)) * 0.6;
            ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(pointer.x, pointer.y); ctx.stroke();
          }
        }
      }
      for (const dot of dots) {
        ctx.globalAlpha = dark ? 0.95 : 0.8;
        ctx.fillStyle = colors[dot.c];
        ctx.shadowColor = colors[dot.c];
        ctx.shadowBlur = 8;
        ctx.beginPath(); ctx.arc(dot.x, dot.y, dot.r, 0, Math.PI * 2); ctx.fill();
      }
      ctx.shadowBlur = 0;
      for (const ripple of ripples) {
        ctx.globalAlpha = Math.max(0, 1 - ripple.age / 60) * 0.5;
        ctx.strokeStyle = colors[1];
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(ripple.x, ripple.y, ripple.age * 4, 0, Math.PI * 2); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    };

    const step = () => {
      for (const dot of dots) {
        if (pointer.active) {
          const dx = dot.x - pointer.x, dy = dot.y - pointer.y;
          const d = Math.hypot(dx, dy);
          if (d < PUSH && d > 0.1) {
            const force = (1 - d / PUSH) * 0.35;
            dot.vx += (dx / d) * force;
            dot.vy += (dy / d) * force;
          }
        }
        const speed = Math.hypot(dot.vx, dot.vy);
        if (speed > MAX_SPEED) { dot.vx *= MAX_SPEED / speed; dot.vy *= MAX_SPEED / speed; }
        if (speed > 0.35) { dot.vx *= 0.97; dot.vy *= 0.97; } // calm down to a slow drift
        dot.x += dot.vx; dot.y += dot.vy;
        if (dot.x < 0 || dot.x > width) { dot.vx *= -1; dot.x = Math.max(0, Math.min(width, dot.x)); }
        if (dot.y < 0 || dot.y > height) { dot.vy *= -1; dot.y = Math.max(0, Math.min(height, dot.y)); }
      }
      for (let i = ripples.length - 1; i >= 0; i--) if (++ripples[i].age > 60) ripples.splice(i, 1);
    };

    let frame = 0;
    let running = false;
    const loop = () => { step(); draw(); frame = requestAnimationFrame(loop); };
    const start = () => { if (!running && !reduce) { running = true; frame = requestAnimationFrame(loop); } };
    const stop = () => { running = false; cancelAnimationFrame(frame); };

    let visible = true;
    const sync = () => (visible && !document.hidden ? start() : stop());
    const io = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync(); });
    io.observe(host);
    document.addEventListener("visibilitychange", sync);

    const ro = new ResizeObserver(() => { resize(); draw(); });
    ro.observe(host);
    const themeWatch = new MutationObserver(() => { readTheme(); draw(); });
    themeWatch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    const local = (e: PointerEvent) => {
      const box = host.getBoundingClientRect();
      return { x: e.clientX - box.left, y: e.clientY - box.top };
    };
    const onMove = (e: PointerEvent) => { Object.assign(pointer, local(e), { active: true }); };
    const onLeave = () => { pointer.active = false; };
    const onDown = (e: PointerEvent) => {
      // Let links, buttons and form fields work normally.
      if ((e.target as HTMLElement).closest("a, button, input, select, textarea, label, form")) return;
      const { x, y } = local(e);
      ripples.push({ x, y, age: 0 });
      for (const dot of dots) {
        const dx = dot.x - x, dy = dot.y - y;
        const d = Math.hypot(dx, dy) || 1;
        if (d < 260) { dot.vx += (dx / d) * (1 - d / 260) * 6; dot.vy += (dy / d) * (1 - d / 260) * 6; }
      }
    };
    if (!reduce) {
      host.addEventListener("pointermove", onMove);
      host.addEventListener("pointerleave", onLeave);
      host.addEventListener("pointerdown", onDown);
    }

    return () => {
      stop();
      io.disconnect();
      ro.disconnect();
      themeWatch.disconnect();
      document.removeEventListener("visibilitychange", sync);
      host.removeEventListener("pointermove", onMove);
      host.removeEventListener("pointerleave", onLeave);
      host.removeEventListener("pointerdown", onDown);
    };
  }, [tone]);

  return <canvas ref={canvasRef} className="heroConstellation" aria-hidden="true" />;
}
