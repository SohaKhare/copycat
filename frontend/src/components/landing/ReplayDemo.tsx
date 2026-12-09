"use client";

import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ScrollToPlugin } from "gsap/ScrollToPlugin";
import { useGSAP } from "@gsap/react";
import { Orb } from "@/components/ui/Brand";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

gsap.registerPlugin(useGSAP, ScrollTrigger, ScrollToPlugin);

/**
 * The landing page's one moment: replay a taught skill on a pretend Downloads
 * folder. Ink is what the person recorded; cocoa is what CopyCat does as it
 * replays. It is a labelled simulation and touches nothing.
 *
 * On wider screens the demo pins in place and scrolling scrubs the replay like a
 * video timeline; Run and Undo drive the same scroll position. Where pinning is
 * unwelcome (phones, reduced motion) Run plays it on a timer instead.
 */

type Subject = "OS" | "DBMS";
type DemoFile = { name: string; subject?: Subject };

const FILES: DemoFile[] = [
  { name: "os-notes-week3.pdf", subject: "OS" },
  { name: "holiday-photo.jpg" },
  { name: "dbms-lecture-2.pdf", subject: "DBMS" },
  { name: "resume-final.docx" },
  { name: "os-assignment-1.pdf", subject: "OS" },
  { name: "dbms-syllabus.pdf", subject: "DBMS" },
];

const STEPS = [
  "Open Downloads",
  "Select the PDFs",
  "Read the first page of each",
  "Create Study/OS and Study/DBMS",
  "Move each file into its folder",
];

const SUBJECTS: Subject[] = ["OS", "DBMS"];
const isPdf = (file: DemoFile) => file.subject !== undefined;

/** Steps completed before each thing becomes visible. */
const SELECTED = 2;
const READ = 3;
const FOLDERS = 4;
const MOVED = 5;

function StepMark({ state }: { state: "done" | "active" | "todo" }) {
  if (state === "done") {
    return (
      <svg viewBox="0 0 16 16" aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-accent">
        <circle cx="8" cy="8" r="7.25" fill="currentColor" />
        <path d="m4.8 8.2 2.2 2.2 4.2-4.6" fill="none" stroke="var(--on-accent)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" className={cn("mt-0.5 h-4 w-4 shrink-0", state === "active" ? "text-accent" : "text-line")}>
      <circle cx="8" cy="8" r="6.75" fill="none" stroke="currentColor" strokeWidth="1.5" />
      {state === "active" && <circle cx="8" cy="8" r="2.5" fill="currentColor" />}
    </svg>
  );
}

function FileRow({ file, selected, labelled, arrived }: { file: DemoFile; selected?: boolean; labelled?: boolean; arrived?: boolean }) {
  return (
    <li
      className={cn(
        "flex items-center justify-between gap-3 rounded-md px-2.5 py-1.5 font-mono text-small transition-colors",
        selected ? "bg-accent-soft" : "bg-transparent",
        arrived && "animate-arrive",
      )}
    >
      <span className="truncate">{file.name}</span>
      {labelled && file.subject && (
        <span className="shrink-0 text-caption text-accent">{file.subject}</span>
      )}
    </li>
  );
}

export function ReplayDemo() {
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<ScrollTrigger | null>(null);
  const [scrollMode, setScrollMode] = useState(false);
  const [scrolled, setScrolled] = useState(0); // 0..1 while pinned
  const [started, setStarted] = useState(false); // timer mode
  const [timed, setTimed] = useState(0); // timer mode: steps completed

  const total = STEPS.length;
  const done = scrollMode ? Math.min(total, Math.floor(scrolled * (total + 0.4))) : timed;
  const progress = scrollMode ? scrolled : timed / total;
  const isStarted = scrollMode ? scrolled > 0.004 : started;
  const finished = isStarted && done >= total;
  const running = isStarted && !finished;

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add("(min-width: 768px) and (prefers-reduced-motion: no-preference)", () => {
        setScrollMode(true);
        trigger.current = ScrollTrigger.create({
          trigger: root.current,
          start: "center center",
          end: () => `+=${Math.round(window.innerHeight * 1.5)}`,
          pin: true,
          anticipatePin: 1,
          onUpdate: (self) => setScrolled(Math.round(self.progress * 200) / 200),
        });
        return () => {
          trigger.current = null;
          setScrollMode(false);
          setScrolled(0);
        };
      });
      return () => mm.revert();
    },
    { scope: root },
  );

  useEffect(() => {
    if (scrollMode || !running) return;
    const timer = setTimeout(() => setTimed((d) => d + 1), timed === 0 ? 450 : 950);
    return () => clearTimeout(timer);
  }, [scrollMode, running, timed]);

  const run = () => {
    if (scrollMode && trigger.current) {
      gsap.to(window, {
        scrollTo: { y: trigger.current.end },
        duration: 0.4 + 3.4 * (1 - scrolled),
        ease: "none",
        overwrite: true,
      });
      return;
    }
    setTimed(0);
    setStarted(true);
  };
  const undo = () => {
    if (scrollMode && trigger.current) {
      gsap.to(window, {
        scrollTo: { y: trigger.current.start },
        duration: 0.9,
        ease: "power2.inOut",
        overwrite: true,
      });
      return;
    }
    setStarted(false);
    setTimed(0);
  };

  const status = finished
    ? "Moved 4 PDFs into 2 folders."
    : running
      ? `Step ${done + 1} of ${total}: ${STEPS[done]}`
      : scrollMode
        ? "Recorded once. Scroll to replay it, or press Run."
        : "Recorded once. Replay it as often as you like.";

  const downloads = FILES.filter((f) => !(isPdf(f) && done >= MOVED));

  return (
    <div ref={root}>
    <figure className="m-0">
      <div role="group" aria-label="Example: replaying a taught skill" className="overflow-hidden rounded-xl border border-line bg-surface">
        <div className="flex items-center gap-3 border-b border-line p-3">
          <p className="flex-1 rounded-md border border-line bg-cream px-3 py-2 text-[15px] text-ink">
            <span className="sr-only">You ask: </span>Sort my PDFs by subject
          </p>
          {finished ? (
            <Button variant="secondary" onClick={undo}>Undo</Button>
          ) : (
            <Button onClick={run} disabled={!scrollMode && running}>{!scrollMode && running ? "Running…" : "Run"}</Button>
          )}
        </div>

        <div className="grid md:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)_minmax(0,1fr)]">
          <div className="border-b border-line p-4 md:border-r md:border-b-0">
            <h3 className="text-small font-medium text-ink-secondary" style={{ letterSpacing: 0, fontWeight: 500 }}>
              Steps it learned
            </h3>
            <ol className="mt-3 space-y-2.5">
              {STEPS.map((step, i) => {
                const state = done > i ? "done" : running && done === i ? "active" : "todo";
                return (
                  <li key={step} className="flex gap-2.5 text-[15px] leading-5">
                    <StepMark state={state} />
                    <span className={state === "todo" ? "text-ink-secondary" : "text-ink"}>{step}</span>
                  </li>
                );
              })}
            </ol>
          </div>

          <div className="border-b border-line p-4 md:border-r md:border-b-0">
            <h3 className="font-mono text-small text-ink-secondary" style={{ letterSpacing: 0, fontWeight: 400 }}>Downloads</h3>
            <ul className="mt-3 space-y-0.5">
              {downloads.map((file) => (
                <FileRow key={file.name} file={file} selected={isPdf(file) && done >= SELECTED} labelled={isPdf(file) && done >= READ} />
              ))}
            </ul>
          </div>

          <div className="p-4">
            <h3 className="font-mono text-small text-ink-secondary" style={{ letterSpacing: 0, fontWeight: 400 }}>Study</h3>
            {done < FOLDERS ? (
              <p className="mt-3 px-2.5 text-small text-ink-muted">No folders yet.</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {SUBJECTS.map((subject) => (
                  <li key={subject}>
                    <p className="px-2.5 font-mono text-small text-accent">{subject}/</p>
                    <ul className="mt-0.5 space-y-0.5 pl-3">
                      {done >= MOVED &&
                        FILES.filter((f) => f.subject === subject).map((file) => (
                          <FileRow key={file.name} file={file} arrived />
                        ))}
                    </ul>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="relative h-0.5 bg-line" aria-hidden="true">
          <div className="absolute inset-y-0 left-0 bg-accent transition-[width] duration-200 ease-out" style={{ width: `${progress * 100}%` }} />
          {STEPS.slice(1).map((step, i) => (
            <span key={step} className="absolute -top-0.5 h-1.5 w-px bg-ink-muted/60" style={{ left: `${((i + 1) / total) * 100}%` }} />
          ))}
        </div>
        <div className="flex min-h-11 items-center justify-between gap-3 bg-cream px-4 py-2.5 text-small">
          <p className="flex items-center gap-2.5" aria-live="polite">
            {finished && <Orb className="h-5 w-5" />}
            <span className={finished ? "text-ink" : "text-ink-secondary"}>{status}</span>
          </p>
          <span className="shrink-0 font-mono text-caption text-ink-muted">{done}/{total}</span>
        </div>
      </div>
      <figcaption className="mt-3 text-small text-ink-muted">
        A simulated run. Nothing here touches your files.
      </figcaption>
    </figure>
    </div>
  );
}
