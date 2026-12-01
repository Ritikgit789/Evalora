"use client";
import { useState, useRef } from "react";
import { FileUp } from "lucide-react";

export default function UploadView({ onStart }: { onStart: (files: { qp: File; as: File }) => void }) {
  const [qpFile, setQpFile] = useState<File | null>(null);
  const [asFile, setAsFile] = useState<File | null>(null);
  const qpInputRef = useRef<HTMLInputElement>(null);
  const asInputRef = useRef<HTMLInputElement>(null);

  const formatMB = (bytes: number) => `${(bytes / (1024 * 1024)).toFixed(2)} MB`;

  const handleStart = () => {
    if (qpFile && asFile) {
      onStart({ qp: qpFile, as: asFile });
    }
  };

  return (
    <div className="workbook-page">
      <div className="workbook-eyebrow-row">
        <span className="eyebrow-label">EVALORA WORKBOOKS · EXAM EVALUATION</span>
        <span className="eyebrow-pill">AI GRADING READY</span>
      </div>

      <div className="workbook-hero">
        <h1 className="workbook-title">
          Check Every Answer
          <span className="workbook-title-accent">With Precision</span>
        </h1>
        <p className="workbook-subtitle">
          Upload a question paper and student answer sheet to map and grade side-by-side.
        </p>
      </div>

      <div className="workbook-frame">
        <div className="workbook-frame-bar">
          <span className="frame-bar-left">EXAM SET · FULL ANSWER MAPPING</span>
          <span className="frame-bar-right">Side-by-Side Check</span>
        </div>

        <div className="workbook-grid">
          {/* Question Paper */}
          <div
            className={`sheet-card ${qpFile ? "has-file" : ""}`}
            onClick={() => qpInputRef.current?.click()}
          >
            <span className="sheet-card-label">QUESTION PAPER (PDF)</span>
            <input
              type="file"
              ref={qpInputRef}
              className="hidden-input"
              accept="application/pdf"
              onChange={(e) => e.target.files?.[0] && setQpFile(e.target.files[0])}
            />
            {qpFile ? (
              <div className="file-pill">
                <div className="pdf-icon">PDF</div>
                <div className="file-info">
                  <span className="file-name">{qpFile.name}</span>
                  <span className="file-meta">{formatMB(qpFile.size)} • Ready</span>
                </div>
                <button
                  type="button"
                  className="remove-btn"
                  onClick={(e) => {
                    e.stopPropagation();
                    setQpFile(null);
                  }}
                >
                  ×
                </button>
              </div>
            ) : (
              <div className="drop-empty">
                <FileUp size={22} />
                <span>Click to upload Question Paper PDF</span>
              </div>
            )}
          </div>

          {/* Answer Sheet */}
          <div
            className={`sheet-card ${asFile ? "has-file" : ""}`}
            onClick={() => asInputRef.current?.click()}
          >
            <span className="sheet-card-label green">ANSWER SHEET (PDF)</span>
            <input
              type="file"
              ref={asInputRef}
              className="hidden-input"
              accept="application/pdf"
              onChange={(e) => e.target.files?.[0] && setAsFile(e.target.files[0])}
            />
            {asFile ? (
              <div className="file-pill">
                <div className="pdf-icon">PDF</div>
                <div className="file-info">
                  <span className="file-name">{asFile.name}</span>
                  <span className="file-meta">{formatMB(asFile.size)} • Ready</span>
                </div>
                <button
                  type="button"
                  className="remove-btn"
                  onClick={(e) => {
                    e.stopPropagation();
                    setAsFile(null);
                  }}
                >
                  ×
                </button>
              </div>
            ) : (
              <div className="drop-empty">
                <FileUp size={22} />
                <span>Click to upload Handwritten Answer Sheet</span>
              </div>
            )}
          </div>
        </div>

        <div className="workbook-footer">
          <p className="action-hint">
            Once both PDFs are loaded, Evalora maps every answer and grades against actual marks.
          </p>
          <button
            type="button"
            className={`start-btn ${qpFile && asFile ? "active" : ""}`}
            onClick={handleStart}
            disabled={!qpFile || !asFile}
          >
            Start Mapping →
          </button>
        </div>
      </div>
    </div>
  );
}
