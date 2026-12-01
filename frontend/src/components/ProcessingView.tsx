"use client";
import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";

const STAGE_MESSAGES: Record<"uploading" | "extracting" | "evaluating", string[]> = {
  uploading: [
    "Uploading exam PDFs...",
    "Checking PDF checksums...",
  ],
  extracting: [
    "Reading question paper...",
    "Extracting questions & marks...",
    "Verifying answer key...",
  ],
  evaluating: [
    "Scanning student answer pages...",
    "Extracting answers from sheets...",
    "Locating multi-page continuations...",
    "Giving numbers & feedback...",
    "Best marks calculating...",
  ],
};

export default function ProcessingView({
  stage = "evaluating",
}: {
  stage?: "uploading" | "extracting" | "evaluating";
}) {
  const [idx, setIdx] = useState(0);
  const messages = STAGE_MESSAGES[stage] || STAGE_MESSAGES.evaluating;

  useEffect(() => {
    setIdx(0);
    const timer = setInterval(() => {
      setIdx((prev) => (prev + 1) % messages.length);
    }, 2400);
    return () => clearInterval(timer);
  }, [stage, messages.length]);

  return (
    <div className="processing-container">
      <div className="processing-card">
        <span className="processing-badge">AI EVALUATION IN PROGRESS</span>
        <div className="processing-orb">
          <Sparkles size={26} />
        </div>
        <h2>Extracting...</h2>
        <p className="processing-subtitle">This may take a while</p>

        <div className="agent-gel-pill" aria-live="polite">
          <span className="gel-dot" />
          <span>{messages[idx]}</span>
        </div>
      </div>
    </div>
  );
}
