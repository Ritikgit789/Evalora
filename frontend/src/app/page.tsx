"use client";
import { useState } from "react";
import UploadView from "../components/UploadView";
import ProcessingView from "../components/ProcessingView";
import ResultsView from "../components/ResultsView";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function Home() {
  const [view, setView] = useState<"UPLOAD" | "PROCESSING" | "RESULTS">("UPLOAD");
  const [stage, setStage] = useState<"uploading" | "extracting" | "evaluating">("uploading");
  const [resultsData, setResultsData] = useState<any>(null);

  const startMapping = async (files: { qp: File; as: File }) => {
    setStage("uploading");
    setView("PROCESSING");

    try {
      const formData = new FormData();
      formData.append("question_paper", files.qp);
      formData.append("answer_sheet", files.as);

      const uploadRes = await fetch(`${API_BASE}/api/upload`, {
        method: "POST",
        body: formData,
      });
      if (!uploadRes.ok) throw new Error(`Upload failed (${uploadRes.status})`);
      const uploadData = await uploadRes.json();
      const sessionId = uploadData.session_id;

      setStage("extracting");
      const extractRes = await fetch(`${API_BASE}/api/extract/questions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
      if (!extractRes.ok) throw new Error(`Extraction failed (${extractRes.status})`);
      const extractData = await extractRes.json();

      setStage("evaluating");
      const evalRes = await fetch(`${API_BASE}/api/evaluate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          questions: extractData.questions,
        }),
      });
      if (!evalRes.ok) throw new Error(`Evaluation failed (${evalRes.status})`);
      const evalData = await evalRes.json();

      setResultsData({
        questions: extractData.questions,
        results: evalData.results,
        answer_sheet_pages: evalData.answer_sheet_pages,
        sessionId,
      });
      setView("RESULTS");
    } catch (error) {
      console.error("Pipeline failed", error);
      alert("Something went wrong during processing. See console.");
      setView("UPLOAD");
    }
  };

  return (
    <>
      {view === "UPLOAD" && <UploadView onStart={startMapping} />}
      {view === "PROCESSING" && <ProcessingView stage={stage} />}
      {view === "RESULTS" && resultsData && <ResultsView data={resultsData} />}
    </>
  );
}
