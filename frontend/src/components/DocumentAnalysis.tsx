import { useEffect, useState } from "react";
import { Button } from "./ui/button";
import { Evidence } from "./Evidence";
import type { Analysis, UploadedDocument } from "../types";
import { secureFetch } from "../lib/api";
import { ExecutionStatus, ReportDownloads } from "./ExecutionStatus";
import { allPages, type RunSummary } from "../lib/procurement";

const nodeLabels: Record<string, string> = {
  ingestion: "Ingestión", text_extraction: "Extracción de texto", structured_extraction: "Extracción estructurada",
  schema_evidence_validation: "Validación de esquema y evidencia", duplicate_detection: "Duplicados",
  currency_normalization: "Normalización monetaria", technical_evaluation: "Evaluación técnica",
  register_results: "Registro de resultados", generate_report: "Reporte", generate_drafts: "Borradores",
  pending_human_review: "Revisión humana pendiente",
};
const statusLabels = { queued: "Preparado", running: "En ejecución", pending_human_review: "Pendiente de revisión humana", failed: "Falló el análisis", cancelled: "Cancelado" };
const technicalLabels = { eligible: "Cumple", clarification_required: "Requiere aclaración", ineligible: "No cumple" };

async function jsonRequest<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await secureFetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Error HTTP ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function DocumentAnalysis({ requisitionId, onReview }: { requisitionId?: string; onReview?: (id: string) => void }) {
  const [files, setFiles] = useState<File[]>([]);
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [provider, setProvider] = useState<"simulated" | "openai">("simulated");
  const [run, setRun] = useState<Analysis | null>(null);
  const [lookupId, setLookupId] = useState("");
  const [previous, setPrevious] = useState<RunSummary[]>([]);
  useEffect(() => { let active = true; allPages<RunSummary>(requisitionId ? `/analyses?requisition_id=${requisitionId}` : "/analyses").then(items => { if (active) setPrevious(items); }).catch(e => { if (active) setError(e.message); }); return () => { active = false; }; }, [requisitionId]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [report, setReport] = useState<Record<string, unknown> | null>(null);

  async function upload() {
    setBusy(true); setError(""); setDocuments([]); setRun(null); setReport(null);
    try {
      for (const file of files) {
        const form = new FormData(); form.append("file", file);
        const doc = await jsonRequest<UploadedDocument>("/api/v1/documents/upload", { method: "POST", body: form });
        setDocuments(current => [...current, doc]);
      }
    } catch (cause) { setError((cause as Error).message); }
    finally { setBusy(false); }
  }

  async function execute() {
    setBusy(true); setError(""); setReport(null);
    try {
      const used = new Set<string>();
      const selections = documents.map((doc, index) => {
        const base = doc.original_name.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 30) || `oferta_${index + 1}`;
        let label = base;
        let suffix = 1;
        while (used.has(label)) label = `${base}_${suffix++}`;
        used.add(label);
        return { document_id: doc.id, offer_id: label };
      });
      const created = await jsonRequest<Analysis>("/api/v1/analyses", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request_id: crypto.randomUUID(), provider, scenario: "generator_demo_v1", documents: selections, requisition_id: requisitionId || null }),
      });
      setRun(created); setLookupId("");
      const result = await jsonRequest<Analysis>(`/api/v1/analyses/${created.id}/execute`, { method: "POST" });
      setRun(result);
    } catch (cause) { setError((cause as Error).message); }
    finally { setBusy(false); }
  }

  async function lookup() {
    setError(""); setReport(null);
    try { setRun(await jsonRequest<Analysis>(`/api/v1/analyses/${lookupId}`)); }
    catch (cause) { setError((cause as Error).message); }
  }

  return <section className="space-y-5 rounded-xl border border-slate-300 bg-white p-5" aria-labelledby="document-analysis-title">
    <div><h2 id="document-analysis-title" className="text-xl font-semibold">Carga y procesamiento documental</h2>
      <p className="mt-2 text-sm text-slate-600">{requisitionId ? "Análisis vinculado a la requisición seleccionada. Comparación USD; otras monedas sin tasa explícita quedan no comparables. Solo el caso DEMO precargado conserva su tasa ficticia EUR/USD 1,10." : "Escenario ficticio explícito: 1.200 kW COP y 1 EUR = 1,10 USD. Seleccione una requisición para usar su requisito."}</p>
      <p className="mt-1 text-xs text-slate-500">Hasta 10 documentos; por defecto 5 MiB y 50 páginas por archivo. OCR local automático para páginas sin texto utilizable; siempre requiere revisión humana.</p></div>
    <div className="flex flex-wrap items-end gap-4">
      <label className="max-w-full text-sm font-medium">Documentos PDF o TXT
        <input className="mt-2 block max-w-full text-sm" type="file" multiple accept=".pdf,.txt" aria-label="Documentos PDF o TXT" disabled={busy}
          onChange={event => { setFiles(Array.from(event.target.files ?? [])); setDocuments([]); }} />
      </label>
      <Button variant="outline" disabled={busy || files.length === 0 || files.length > 10} onClick={upload}>Cargar documentos</Button>
      <label className="text-sm font-medium">Proveedor de extracción
        <select className="mt-2 block rounded-lg border bg-white p-2" aria-label="Proveedor de extracción" value={provider} disabled={busy}
          onChange={event => setProvider(event.target.value as typeof provider)}>
          <option value="simulated">Simulado · Sin IA ni credenciales</option>
          <option value="openai">OpenAI · Extracción real</option>
        </select>
      </label>
      <Button disabled={busy || documents.length === 0} onClick={execute}>{busy ? "Procesando…" : "Analizar documentos cargados"}</Button>
    </div>
    <p className="text-xs text-slate-500">{provider === "simulated"
      ? "Simulado: parser reproducible de líneas del caso ficticio. No usa un LLM ni calcula consumo de IA."
      : "OpenAI: envía el texto extraído al proveedor. Requiere OPENAI_API_KEY en el backend; no cambia a simulación si falta."}</p>
    {documents.length > 0 && <ul className="space-y-1 text-sm" aria-label="Documentos cargados">{documents.map(doc => <li key={doc.id}>
      {doc.original_name} · {doc.size_bytes} bytes · almacenamiento {doc.storage_backend}
      {" · "}<a className="text-teal-800 underline" href={`/api/v1/documents/${doc.id}/original`}>Original</a>
      <span className="block break-all text-xs text-slate-500">SHA-256: {doc.sha256}</span>
    </li>)}</ul>}
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
    <div className="flex flex-wrap items-end gap-3 border-t pt-4">
      <label className="flex-1 text-sm">Consultar un análisis anterior
        <select value={lookupId} onChange={event => setLookupId(event.target.value)}><option value="">Seleccione por fecha y modo</option>{previous.map((item, index) => <option key={item.id} value={item.id}>Análisis {index + 1} · {new Date(item.created_at).toLocaleString("es")} · {item.provider === "simulated" ? "Simulado" : "Real · OpenAI"}</option>)}</select>
      </label>
      <Button variant="outline" disabled={!lookupId || busy} onClick={lookup}>Consultar estado</Button>
    </div>
    {run && <div className="space-y-4" aria-label="Análisis documental actual">
      <ExecutionStatus run={run} onChange={setRun} />
      <div role="status" className="rounded-lg bg-slate-50 p-3 text-sm"><strong>{statusLabels[run.status]}</strong> · {run.provider === "simulated" ? "Extracción simulada, sin IA" : "Proveedor OpenAI"}
        <p className="mt-1 break-all text-xs">Ejecución: {run.id} · Paso: {nodeLabels[run.current_node ?? ""] ?? "Preparación"}</p></div>
      {run.error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{run.error.message} ({run.error.code}). No se publica una recomendación parcial.</p>}
      <details className="text-sm"><summary className="cursor-pointer text-teal-800">Ver progreso del workflow</summary><ol className="mt-2 list-decimal pl-5">{run.events.map((event, index) => <li key={index}>{nodeLabels[event.node] ?? event.node}: {event.event === "completed" ? "Completado" : event.event === "started" ? "Inicio" : "Error"}</li>)}</ol></details>
      {run.result && <>
        {onReview && <Button onClick={() => onReview(run.id)}>Abrir revisión persistida</Button>}
        <h3 className="font-semibold">Resultado documental: {run.result.evaluation.recommended_offer_id ?? "Sin ofertas comparables"}</h3>
        <p className="text-sm">Ranking por precio/plazo: {run.result.evaluation.ranking.join(" → ") || "Sin ranking"}. Revisión humana obligatoria.</p>
        <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-slate-50"><tr>{["Oferta", "Estado técnico", "Precio USD", "Entrega", "Garantía", "Duplicado"].map(label => <th scope="col" className="p-3" key={label}>{label}</th>)}</tr></thead>
          <tbody>{run.result.evaluation.results.map(item => {
            const offer = run.result!.offers.find(offer => offer.id === item.offer_id)!;
            return <tr key={item.offer_id} data-testid={`document-offer-${item.offer_id}`} className="border-t"><th scope="row" className="p-3">{item.offer_id}</th><td className="p-3">{technicalLabels[item.technical_status]}</td>
              <td className="p-3 font-mono">{item.normalized_price_usd ?? "No comparable"}</td><td className="p-3">{offer.delivery_days ? `${offer.delivery_days.value} días` : "No indicada"}</td>
              <td className="p-3">{offer.warranty_months ? `${offer.warranty_months.value} meses` : "No indicada"}</td><td className="p-3">{item.duplicate_of ? `Duplicado de ${item.duplicate_of}` : "No detectado"}</td></tr>;
          })}</tbody></table></div>
        <div className="grid gap-3 md:grid-cols-2">{run.result.evaluation.results.map(item => <article key={item.offer_id} className="rounded-lg border p-4">
          <h4 className="font-semibold">Documento {item.offer_id} · Evidencias</h4><ul className="mt-2 list-disc pl-4 text-sm text-slate-600">{item.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
          <Evidence uploaded offer={run.result!.offers.find(offer => offer.id === item.offer_id)!} />
        </article>)}</div>
        <div className="flex flex-wrap gap-3">
          <Button variant="outline" onClick={async () => {
            try { setReport(await jsonRequest<Record<string, unknown>>(`/api/v1/analyses/${run.id}/report`)); }
            catch (cause) { setError((cause as Error).message); }
          }}>Consultar reporte</Button>
          <Button asChild variant="outline"><a download href={`/api/v1/analyses/${run.id}/report?download=true`}>Descargar reporte TXT</a></Button>
          <ReportDownloads id={run.id} />
        </div>
        {report && <details open><summary className="cursor-pointer text-sm font-medium">Reporte JSON con evidencias</summary><pre className="mt-2 max-h-96 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">{JSON.stringify(report, null, 2)}</pre></details>}
        <section aria-label="Borradores de consultas"><h3 className="font-semibold">Consultas · Borradores no enviados</h3>
          {run.drafts.length === 0 && <p className="mt-2 text-sm text-slate-500">No se generaron consultas.</p>}
          {run.drafts.map(draft => <article key={draft.offer_id} className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-4"><h4 className="text-sm font-semibold">{draft.subject}</h4><pre className="mt-2 whitespace-pre-wrap font-sans text-sm leading-relaxed">{draft.body}</pre></article>)}
        </section>
      </>}
      <details className="text-sm"><summary className="cursor-pointer text-teal-800">Ver consumo, latencia y reintentos</summary>
        <ul className="mt-2 space-y-2">{run.metrics.map((metric, index) => <li className="rounded border p-3 text-xs" key={index}>
          {metric.provider} · {metric.model} · Intento {metric.attempt} · {metric.latency_ms} ms · Llamadas reales intentadas: {metric.real_calls}
          {metric.outcome === "started" && <p className="text-amber-900">Intento interrumpido o en curso: consumo final desconocido; puede haberse realizado la llamada.</p>}
          <p>Tokens entrada/salida: {metric.input_tokens ?? "No disponible"} / {metric.output_tokens ?? "No disponible"} · Costo estimado USD: {metric.simulated ? "No aplica (simulado)" : metric.estimated_cost_usd ?? "No disponible sin uso y tarifas"}</p>
          {metric.error_code && <p>Error: {metric.error_code}</p>}
        </li>)}</ul>
      </details>
    </div>}
  </section>;
}
