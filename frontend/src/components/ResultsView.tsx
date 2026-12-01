"use client";
import { useState, useEffect } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function ResultsView({ data }: { data: any }) {
  const firstId = data?.results?.[0]?.question_id ?? null;
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>(() =>
    firstId ? { [firstId]: true } : {}
  );
  const [activeQ, setActiveQ] = useState<string | null>(firstId);
  const [zoom, setZoom] = useState<number>(100);
  const [currentPage, setCurrentPage] = useState<number>(1);

  const totalPagesCount = data?.answer_sheet_pages || 1;
  const allExpanded =
    data?.results?.length > 0 &&
    data.results.every((r: any) => Boolean(expandedIds[r.question_id]));

  const totalAwarded = (data?.results || []).reduce(
    (sum: number, r: any) => sum + Number(r.marks_awarded || 0),
    0
  );
  const totalPossible = (data?.results || []).reduce(
    (sum: number, r: any) => sum + Number(r.total_marks || 0),
    0
  );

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
          <button type="button" className="expand-btn" onClick={toggleExpandAll}>
            {allExpanded ? "Collapse All" : "Expand All"}
          </button>
        </div>

        <div className="questions-list">
          {data?.results?.map((res: any) => {
            const q = data.questions.find((item: any) => item.id === res.question_id);
            const isExpanded = Boolean(expandedIds[res.question_id]);

            return (
              <div
                className={`question-card ${isExpanded ? "expanded" : ""}`}
                key={res.question_id}
              >
                <div className="q-header" onClick={() => toggleQuestion(res.question_id)}>
                  <div className="q-id-circle">{res.question_id}</div>
                  <div className="q-text">{q?.text || "Unknown Question"}</div>

                  <div className="q-actions">
                    {res.requires_review && (
                      <div
                        className="review-badge"
                        title={`Confidence: ${res.confidence_score}%`}
                      >
                        Review
                      </div>
                    )}
                    <div
                      className={`score-pill ${
                        res.marks_awarded === res.total_marks ? "full" : "partial"
                      }`}
                    >
                      {res.marks_awarded}/{res.total_marks}
                    </div>
                    {isExpanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
                  </div>
                </div>

                {isExpanded && (
                  <div className="ai-feedback-box">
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
                  const activeRes = data?.results?.find(
                    (r: any) => r.question_id === activeQ
                  );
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
                  const activeRes = data?.results?.find(
                    (r: any) => r.question_id === activeQ
                  );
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
    </div>
  );
}
