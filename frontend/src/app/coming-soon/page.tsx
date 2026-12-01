"use client";
import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Sparkles, ArrowLeft } from "lucide-react";

const SECTION_META: Record<string, { title: string; subtitle: string; preview: string }> = {
  home: {
    title: "Teacher Command Center",
    subtitle: "A daily overview of graded papers, pending reviews, and class accuracy trends.",
    preview: "Recent exam runs, average scores, and quick-launch grading shortcuts.",
  },
  classroom: {
    title: "My Classroom & Batches",
    subtitle: "Organize students by batch or section and grade 30+ answer sheets in one upload.",
    preview: "Student rosters, batch PDF grading, and per-student scorecards.",
  },
  assignments: {
    title: "Homework & Assignments",
    subtitle: "Auto-check weekly practice sheets and share instant feedback with students.",
    preview: "Rubric templates, MCQ auto-checks, and downloadable student reports.",
  },
  library: {
    title: "Question Paper Library",
    subtitle: "Reuse your cached question papers, marking schemes, and answer keys anytime.",
    preview: "Checksum-indexed question banks with instant 1-click re-evaluation.",
  },
  toolkit: {
    title: "AI Teacher's Toolkit",
    subtitle: "Generate balanced question papers, model answer keys, and custom rubrics in seconds.",
    preview: "Paper generator, difficulty balancer, and rubric builder.",
  },
};

function ComingSoonContent() {
  const searchParams = useSearchParams();
  const section = searchParams.get("section") || "home";
  const meta = SECTION_META[section] || SECTION_META.home;

  return (
    <div className="workbook-page">
      <div className="workbook-eyebrow-row">
        <span className="eyebrow-label">EVALORA WORKBOOKS · ROADMAP PREVIEW</span>
        <span className="eyebrow-pill">COMING SOON</span>
      </div>

      <div className="coming-soon-card">
        <div className="coming-soon-icon">
          <Sparkles size={24} />
        </div>
        <h1 className="coming-soon-title">{meta.title}</h1>
        <p className="coming-soon-subtitle">{meta.subtitle}</p>

        <div className="coming-soon-preview">
          <span className="coming-soon-preview-label">INCLUDED IN THIS MODULE</span>
          <p>{meta.preview}</p>
        </div>

        <Link href="/" className="back-to-exams-btn">
          <ArrowLeft size={16} /> Back to Exam Grader
        </Link>
      </div>
    </div>
  );
}

export default function ComingSoonPage() {
  return (
    <Suspense fallback={<div className="workbook-page">Loading...</div>}>
      <ComingSoonContent />
    </Suspense>
  );
}
