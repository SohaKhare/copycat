"use client";

import { useRef, type ReactNode } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ScrollToPlugin } from "gsap/ScrollToPlugin";
import { SplitText } from "gsap/SplitText";
import { useGSAP } from "@gsap/react";

gsap.registerPlugin(useGSAP, ScrollTrigger, ScrollToPlugin, SplitText);

/**
 * Landing page choreography. Three things only:
 *  1. one hero entrance: headline lines rise out of a mask, then the rest fades in
 *  2. quiet scroll reveals for the sections below the demo
 *  3. anchor links scroll with GSAP (the demo pins, so native jumps would misjudge)
 * The pinned, scroll-scrubbed demo lives in ReplayDemo. Everything here is skipped
 * for people who prefer reduced motion, and the CSS that hides things before the
 * reveal is behind the same media query.
 */
export function LandingMotion({ children }: { children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);

  useGSAP(
    (_, contextSafe) => {
      const el = root.current;
      if (!el || !contextSafe) return;

      const onAnchor = contextSafe((event: MouseEvent) => {
        const link = (event.target as HTMLElement).closest<HTMLAnchorElement>('a[href^="#"]');
        const hash = link?.getAttribute("href");
        if (!hash || hash.length < 2 || !el.querySelector(hash)) return;
        event.preventDefault();
        gsap.to(window, {
          scrollTo: { y: hash, offsetY: 24 },
          duration: 1.1,
          ease: "power3.inOut",
        });
      });
      el.addEventListener("click", onAnchor);

      const mm = gsap.matchMedia();
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        // 1. Hero entrance.
        const title = el.querySelector<HTMLElement>("[data-hero-title]");
        if (title) {
          gsap.set(title, { visibility: "visible" });
          SplitText.create(title, {
            type: "lines",
            mask: "lines",
            autoSplit: true,
            onSplit: (self) =>
              gsap.from(self.lines, {
                yPercent: 115,
                duration: 1.05,
                stagger: 0.12,
                ease: "power4.out",
              }),
          });
        }
        gsap.to(el.querySelectorAll("[data-hero-fade]"), {
          opacity: 1,
          y: 0,
          duration: 0.8,
          stagger: 0.1,
          delay: 0.5,
          ease: "power3.out",
        });

        // 2. Section headings rise out of a mask as they arrive.
        el.querySelectorAll<HTMLElement>("[data-reveal-lines]").forEach((heading) => {
          gsap.set(heading, { visibility: "visible" });
          SplitText.create(heading, {
            type: "lines",
            mask: "lines",
            autoSplit: true,
            onSplit: (self) =>
              gsap.from(self.lines, {
                yPercent: 115,
                duration: 0.9,
                stagger: 0.1,
                ease: "power4.out",
                scrollTrigger: { trigger: heading, start: "top 88%", once: true },
              }),
          });
        });

        // Rows and blocks fade up together as each group enters.
        ScrollTrigger.batch(el.querySelectorAll("[data-row], [data-reveal]"), {
          start: "top 90%",
          once: true,
          onEnter: (batch) =>
            gsap.to(batch, {
              opacity: 1,
              y: 0,
              duration: 0.8,
              stagger: 0.1,
              ease: "power3.out",
            }),
        });
      });

      return () => {
        el.removeEventListener("click", onAnchor);
        mm.revert();
      };
    },
    { scope: root },
  );

  return (
    <div ref={root} className="landing flex flex-1 flex-col">
      {children}
    </div>
  );
}
