import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { Analysis, UploadedDocument } from "../types";
import { useUser } from "./Auth";
import { Button } from "./ui/button";

type Execution = { status: string; attempts: number; max_attempts: number; history: { event: string; at: string; attempt?: number; error_code?: string }[] };
const labels: Record<string, string> = { queued: "Pendiente", claimed: "En procesamiento", completed: "Completado", failed: "Fallido", cancelled: "Cancelado", retry_authorized: "Reintento autorizado", attempt_limit: "Límite de intentos" };
export function ExecutionStatus({ run, onChange }: { run: Analysis; onChange: (run: Analysis) => void }) {
  const user = useUser();
  const [execution, setExecution] = useState<Execution | null>(null);
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const next = await api<Execution>(`/analyses/${run.id}/execution`);
        if (active) { setExecution(next); setError(""); }
        const state = await api<Analysis>(`/analyses/${run.id}`);
        if (active && (state.status !== run.status || state.events.length !== run.events.length)) onChange(state);
        const request = await api<{ documents: UploadedDocument[] }>(`/analyses/${run.id}/quality`);
        if (active) setDocuments(request.documents);
      } catch (cause) { if (active) setError((cause as Error).message); }
    }
    void refresh();
    const timer = ["queued", "running"].includes(run.status) ? window.setInterval(refresh, 2000) : undefined;
    return () => { active = false; window.clearInterval(timer); };
  }, [run.id, run.status]);
  async function action(name: "retry" | "cancel") {
    setBusy(true);
    try { onChange(await api<Analysis>(`/analyses/${run.id}/${name}`, {})); }
    catch (cause) { setError((cause as Error).message); }
    finally { setBusy(false); }
  }
  const authorized = user && ["ADMIN", "PROCUREMENT"].includes(user.role);
  const completed = new Set(run.events.filter(e => e.event === "completed").map(e => e.node)).size;
  return <section className="space-y-3 rounded-lg border bg-slate-50 p-4" aria-label="Operación y calidad documental">
    <label className="text-sm font-medium">Progreso de procesamiento<progress className="mt-2 block h-3 w-full accent-teal-700" max={11} value={completed} /></label>
    <p className="text-xs">{completed}/11 pasos · Intentos de ejecución: {execution?.attempts ?? 0}/{execution?.max_attempts ?? "—"}. Recuperación automática tras interrupciones.</p>
    {error && <p role="alert" className="error">No se pudo actualizar el progreso: {error}</p>}
    {authorized && execution?.status === "failed" && execution.attempts < execution.max_attempts && <Button disabled={busy} variant="outline" onClick={() => action("retry")}>Autorizar reintento</Button>}
    {authorized && ["pending", "processing"].includes(execution?.status ?? "") && <Button disabled={busy} variant="outline" onClick={() => action("cancel")}>Cancelar procesamiento</Button>}
    <details><summary className="cursor-pointer text-sm font-medium">Historial de ejecuciones y errores</summary><ol className="mt-2 space-y-1 text-xs">{execution?.history.map((item, index) => <li key={index}>{new Date(item.at).toLocaleString()} · {labels[item.event] ?? item.event}{item.attempt ? ` · Intento ${item.attempt}` : ""}{item.error_code ? ` · ${item.error_code}` : ""}</li>)}</ol></details>
    <div className="space-y-2 text-sm" aria-label="Estado del OCR">{documents.map(doc => <div key={doc.id}><strong>{doc.original_name}</strong> · {doc.text_status}{doc.error_code && <span className="text-red-800"> · {doc.error_code}</span>}{doc.pages?.map(page => <p key={page.number} className={page.quality_warnings.length ? "text-amber-900" : "text-slate-600"}>Página {page.number}: {page.origin === "ocr" ? `OCR local · Confianza mínima ${page.confidence ?? "desconocida"}% · Revisión humana requerida` : "Texto nativo"}{!page.complete && " · INCOMPLETA"}{page.quality_warnings.length > 0 && ` · ${page.quality_warnings.join(", ")}`}</p>)}</div>)}</div>
  </section>;
}

export function ReportDownloads({ id, version }: { id: string; version?: number }) {
  return <>{["pdf", "xlsx", "json"].map(format => <Button key={format} asChild variant="outline"><a download href={`/api/v1/analyses/${id}/${format === "json" ? "export.json?" : `report?format=${format}&`}${version ? `version=${version}` : ""}`}>Descargar reporte {format === "xlsx" ? "Excel" : format.toUpperCase()}</a></Button>)}</>;
}
