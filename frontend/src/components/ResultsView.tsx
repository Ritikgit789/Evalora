"use client";
import { useState, useEffect } from "react";
import { ChevronDown, ChevronUp, Share2, Check, Copy, Download, X, Pencil } from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function ResultsView({ data }: { data: any }) {
  const firstId = data?.results?.[0]?.question_id ?? null;
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>(() =>
    firstId ? { [firstId]: true } : {}
  );
  const [activeQ, setActiveQ] = useState<string | null>(firstId);
  const [zoom, setZoom] = useState<number>(100);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [overrides, setOverrides] = useState<Record<string, number>>({});
  const [editingQ, setEditingQ] = useState<string | null>(null);
  const [showReport, setShowReport] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);

  const totalPagesCount = data?.answer_sheet_pages || 1;
  const getMarks = (res: any) =>
    overrides[res.question_id] !== undefined ? overrides[res.question_id] : Number(res.marks_awarded || 0);

  const allExpanded =
    data?.results?.length > 0 &&
    data.results.every((r: any) => Boolean(expandedIds[r.question_id]));

  const totalAwarded = (data?.results || []).reduce((sum: number, r: any) => sum + getMarks(r), 0);
  const totalPossible = (data?.results || []).reduce(
    (sum: number, r: any) => sum + Number(r.total_marks || 0),
    0
  );
  const pct = totalPossible > 0 ? Math.round((totalAwarded / totalPossible) * 100) : 0;

  const scrollToPage = (pageNum: number) => {
    const clamped = Math.max(1, Math.min(totalPagesCount, pageNum));
    setCurrentPage(clamped);
    const pageEl = document.getElementById(`page-${clamped}`);
    if (pageEl) {
      pageEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  };

  useEffect(() => {
    if (activeQ && data?.results) {
      const activeRes = data.results.find((r: any) => r.question_id === activeQ);
      if (activeRes?.answer_locations?.length > 0) {
        scrollToPage(activeRes.answer_locations[0].page);
      }
    }
  }, [activeQ, data]);

  const toggleQuestion = (qId: string) => {
    const willOpen = !expandedIds[qId];
    setExpandedIds((prev) => ({ ...prev, [qId]: willOpen }));
    if (willOpen) setActiveQ(qId);
  };

  const toggleExpandAll = () => {
    if (allExpanded) {
      setExpandedIds({});
    } else {
      const next: Record<string, boolean> = {};
      (data?.results || []).forEach((r: any) => {
        next[r.question_id] = true;
      });
      setExpandedIds(next);
    }
  };

  const handleMarkChange = (qId: string, maxMarks: number, rawVal: string) => {
    const num = parseFloat(rawVal);
    if (isNaN(num)) return;
    const clamped = Math.max(0, Math.min(maxMarks, num));
    setOverrides((prev) => ({ ...prev, [qId]: clamped }));
  };

  const strongQs = (data?.results || []).filter((r: any) => getMarks(r) >= Number(r.total_marks || 1));
  const weakQs = (data?.results || []).filter((r: any) => getMarks(r) < Number(r.total_marks || 1) * 0.5);

  const buildWhatsAppSummary = () => {
    const lines = [
      `*Evalora Exam Report*`,
      `Score: *${totalAwarded} / ${totalPossible}* (${pct}%)`,
      strongQs.length ? `Strong: Q${strongQs.map((r: any) => r.question_id).join(", Q")}` : "",
      weakQs.length ? `Needs Practice: Q${weakQs.map((r: any) => r.question_id).join(", Q")}` : "",
      "",
      ...(data?.results || []).slice(0, 5).map(
        (r: any) => `• Q${r.question_id}: ${getMarks(r)}/${r.total_marks} — ${r.feedback}`
      ),
    ].filter(Boolean);
    return lines.join("\n");
  };

  const handleCopySummary = async () => {
    await navigator.clipboard.writeText(buildWhatsAppSummary());
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadCSV = () => {
    const escapeCsv = (val: any) => `"${String(val ?? "").replace(/"/g, '""')}"`;
    const rows = [
      ["Question ID", "Marks Awarded", "Total Marks", "Student Answer", "Feedback", "Insight"],
      ...(data?.results || []).map((r: any) => [
        r.question_id,
        getMarks(r),
        r.total_marks,
        r.student_answer || "",
        r.feedback || "",
        r.insight || "",
      ]),
    ];
    const csv = rows.map((row) => row.map(escapeCsv).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `evalora-report-${data?.sessionId?.slice(0, 8) || "results"}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="results-container">
      {/* Left Panel: Questions */}
      <div className="questions-panel">
        <div className="panel-header">
          <div className="panel-title-group">
            <h3>Extracted Questions</h3>
            <span className="total-score-badge">
              Score: {totalAwarded} / {totalPossible}
            </span>
          </div>
          <div className="panel-header-actions">
            <button type="button" className="report-btn" onClick={() => setShowReport(true)}>
              <Share2 size={13} /> Parent Report
            </button>
            <button type="button" className="expand-btn" onClick={toggleExpandAll}>
              {allExpanded ? "Collapse All" : "Expand All"}
            </button>
          </div>
        </div>

        <div className="questions-list">
          {data?.results?.map((res: any) => {
            const q = data.questions.find((item: any) => item.id === res.question_id);
            const isExpanded = Boolean(expandedIds[res.question_id]);
            const marks = getMarks(res);
            const isEdited = overrides[res.question_id] !== undefined;
            const isEditing = editingQ === res.question_id;

            return (
              <div
                className={`question-card ${isExpanded ? "expanded" : ""}`}
                key={res.question_id}
              >
                <div className="q-header" onClick={() => toggleQuestion(res.question_id)}>
                  <div className="q-id-circle">{res.question_id}</div>
                  <div className="q-text">{q?.text || "Unknown Question"}</div>

                  <div className="q-actions" onClick={(e) => e.stopPropagation()}>
                    {res.requires_review && (
                      <div
                        className="review-badge"
                        title={`Confidence: ${res.confidence_score}%`}
                      >
                        Review
                      </div>
                    )}
                    {isEditing ? (
                      <div className="score-edit-wrap">
                        <input
                          type="number"
                          min={0}
                          max={res.total_marks}
                          step={0.5}
                          defaultValue={marks}
                          className="score-input"
                          autoFocus
                          onBlur={(e) => {
                            handleMarkChange(res.question_id, res.total_marks, e.target.value);
                            setEditingQ(null);
                          }}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") {
                              handleMarkChange(
                                res.question_id,
                                res.total_marks,
                                (e.target as HTMLInputElement).value
                              );
                              setEditingQ(null);
                            }
                          }}
                        />
                        <span>/{res.total_marks}</span>
                      </div>
                    ) : (
                      <button
                        type="button"
                        className={`score-pill ${marks === res.total_marks ? "full" : "partial"}`}
                        title="Click to edit marks"
                        onClick={() => setEditingQ(res.question_id)}
                      >
                        {marks}/{res.total_marks}
                        {isEdited && <span className="edited-dot" title="Teacher edited">•</span>}
                        <Pencil size={10} style={{ marginLeft: 4, opacity: 0.7 }} />
                      </button>
                    )}
                    <span onClick={() => toggleQuestion(res.question_id)} style={{ cursor: "pointer" }}>
                      {isExpanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
                    </span>
                  </div>
                </div>

                {isExpanded && (
                  <div className="ai-feedback-box">
                    <div className="student-answer-block">
                      <h4>Student&apos;s Answer</h4>
                      <p className="student-answer-text">
                        {res.student_answer
                          ? res.student_answer
                          : "No handwritten answer detected on the sheet."}
                      </p>
                    </div>
                    {Array.isArray(res.rubric_breakdown) && res.rubric_breakdown.length > 0 && (
                      <div className="rubric-list">
                        {res.rubric_breakdown.map((item: any, idx: number) => (
                          <span key={idx} className={`rubric-chip ${item.met ? "met" : "missed"}`}>
                            {item.met ? "✓" : "✗"} {item.point}
                          </span>
                        ))}
                      </div>
                    )}
                    <h4>AI Feedback</h4>
                    <p>{res.feedback}</p>
                    {res.insight && (
                      <p className="insight-text">
                        <strong>Insight:</strong> {res.insight}
                      </p>
                    )}
                    {res.requires_review && (
                      <p className="review-text">
                        <strong>System Note:</strong> Low AI confidence ({res.confidence_score}%).
                        Please verify this grading manually.
                      </p>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Right Panel: Answer Sheet */}
      <div className="answer-panel">
        <div className="answer-header">
          <h3>Answer Sheet ({totalPagesCount} Pages)</h3>
          <div className="answer-controls">
            <div className="zoom-controls">
              <button
                type="button"
                className="toolbar-btn"
                onClick={() => setZoom((z) => Math.max(60, z - 15))}
              >
                -
              </button>
              <span>{zoom}%</span>
              <button
                type="button"
                className="toolbar-btn"
                onClick={() => setZoom((z) => Math.min(160, z + 15))}
              >
                +
              </button>
            </div>
            <div className="pagination">
              <button
                type="button"
                className="toolbar-btn"
                onClick={() => scrollToPage(currentPage - 1)}
                disabled={currentPage <= 1}
              >
                {"<"}
              </button>
              <span>
                {(() => {
                  const activeRes = data?.results?.find((r: any) => r.question_id === activeQ);
                  const pages = activeRes?.answer_locations?.map((l: any) => l.page) || [];
                  if (pages.length > 1) return `Pages ${pages.join(", ")}`;
                  return `Page ${currentPage}`;
                })()}
              </span>
              <button
                type="button"
                className="toolbar-btn"
                onClick={() => scrollToPage(currentPage + 1)}
                disabled={currentPage >= totalPagesCount}
              >
                {">"}
              </button>
            </div>
          </div>
        </div>

        <div className="pdf-viewer-wrapper">
          {Array.from({ length: totalPagesCount }).map((_, pageIndex) => {
            const pageNum = pageIndex + 1;
            const imgSrc = `${API_BASE}/uploads/${data.sessionId}/page_${pageIndex}.png`;

            return (
              <div
                id={`page-${pageNum}`}
                key={pageNum}
                className="pdf-page"
                style={{ width: `${zoom}%`, maxWidth: "1000px" }}
              >
                <img
                  src={imgSrc}
                  alt={`Answer Sheet Page ${pageNum}`}
                  style={{ display: "block", width: "100%" }}
                />

                {(() => {
                  if (!activeQ) return null;
                  const activeRes = data?.results?.find((r: any) => r.question_id === activeQ);
                  const locsOnThisPage =
                    activeRes?.answer_locations?.filter((l: any) => l.page === pageNum) || [];

                  return locsOnThisPage.map((loc: any, idx: number) => {
                    const { bbox, img_width, img_height } = loc;
                    if (!bbox || !img_width || !img_height) return null;
                    const leftPct = (bbox.x0 / img_width) * 100;
                    const topPct = (bbox.y0 / img_height) * 100;
                    const widthPct = ((bbox.x1 - bbox.x0) / img_width) * 100;
                    const heightPct = ((bbox.y1 - bbox.y0) / img_height) * 100;
                    const isMultiPage = (activeRes?.answer_locations?.length || 0) > 1;
                    const tagLabel = isMultiPage
                      ? `Q${activeRes.question_id} (P${pageNum})`
                      : `Q${activeRes.question_id}`;

                    return (
                      <div
                        key={`bbox-${activeRes.question_id}-${pageNum}-${idx}`}
                        className="highlight-box"
                        style={{
                          left: `${leftPct}%`,
                          top: `${topPct}%`,
                          width: `${widthPct}%`,
                          height: `${heightPct}%`,
                        }}
                      >
                        <div className="q-tag">{tagLabel}</div>
                      </div>
                    );
                  });
                })()}
              </div>
            );
          })}
        </div>
      </div>

      {/* Parent Report Modal */}
      {showReport && (
        <div className="modal-backdrop" onClick={() => setShowReport(false)}>
          <div className="report-modal" onClick={(e) => e.stopPropagation()}>
            <div className="report-modal-header">
              <div>
                <span className="eyebrow-label">EVALORA · PARENT REPORT</span>
                <h2>Student Performance Summary</h2>
              </div>
              <button type="button" className="toolbar-btn" onClick={() => setShowReport(false)}>
                <X size={16} />
              </button>
            </div>

            <div className="report-score-banner">
              <div>
                <span className="report-big-score">{totalAwarded} / {totalPossible}</span>
                <span className="report-pct">({pct}%)</span>
              </div>
              <span className="eyebrow-pill">{pct >= 75 ? "STRONG" : pct >= 45 ? "AVERAGE" : "NEEDS SUPPORT"}</span>
            </div>

            <div className="report-analytics-grid">
              <div className="analytics-box strong">
                <h4>Strengths</h4>
                <p>{strongQs.length ? `Q${strongQs.map((r: any) => r.question_id).join(", Q")}` : "None yet"}</p>
              </div>
              <div className="analytics-box weak">
                <h4>Needs Practice</h4>
                <p>{weakQs.length ? `Q${weakQs.map((r: any) => r.question_id).join(", Q")}` : "All topics above 50%"}</p>
              </div>
            </div>

            <div className="report-modal-actions">
              <button type="button" className="start-btn active" onClick={handleCopySummary}>
                {copied ? <Check size={15} /> : <Copy size={15} />}
                {copied ? " Copied for WhatsApp!" : " Copy WhatsApp Summary"}
              </button>
              <button type="button" className="expand-btn" onClick={handleDownloadCSV}>
                <Download size={15} /> Download CSV
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
