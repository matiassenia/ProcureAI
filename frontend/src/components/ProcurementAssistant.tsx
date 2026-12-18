import { useEffect, useState } from "react";
import { Button } from "./ui/button";
import { secureFetch } from "../lib/api";
import { allPages, type Requisition, type RunSummary } from "../lib/procurement";

type Source = { kind: string; identifier: string; evaluation_version: number | null; page: number | null; quote: string | null };
type Answer = { status: string; mode: string; result: { answer: string; data: unknown; sources: Source[]; evaluation_version: number | null; insufficient_information: boolean }; usage: { real_calls: number; input_tokens: number | null; output_tokens: number | null; cost_usd: string | null } };
type QualityRun = { id: string; dataset_version: string; model: string; provider: string; simulated: boolean; prompt_version: string; summary: Record<string, unknown> };
const topics = [["auto", "Detectar consulta"], ["requisition", "Requisición"], ["offers", "Ofertas y proveedores"], ["eligibility", "Elegibilidad técnica"], ["comparison", "Comparación monetaria"], ["missing", "Datos faltantes"], ["evidence", "Evidencias"], ["decisions", "Decisiones humanas"], ["history", "Historial de evaluaciones"], ["queries", "Consultas pendientes"]];
const metricLabels: Record<string, string> = { field_accuracy: "Exactitud por campo", evidence_precision: "Precisión de evidencia", missing_detection: "Detección de faltantes", hallucination_rate: "Afirmaciones indebidas", invalid_response_rate: "Respuestas inválidas", failed_document_rate: "Documentos fallidos", ingestion_accuracy: "Exactitud de ingestión", duplicate_accuracy: "Detección de duplicados", mean_latency_ms: "Latencia media (ms)", input_tokens: "Tokens de entrada", output_tokens: "Tokens de salida", estimated_cost_usd: "Costo estimado (USD)", mean_cost_per_document_usd: "Costo medio por documento (USD)", real_calls: "Intentos reales" };

export function ProcurementAssistant({ administrative = false, analysisId = "", requisitionId = "" }: { administrative?: boolean; analysisId?: string; requisitionId?: string }) {
  const [analysis, setAnalysis] = useState(analysisId);
  const [requisition, setRequisition] = useState(requisitionId);
  const [processes, setProcesses] = useState<Requisition[]>([]);
  const [analyses, setAnalyses] = useState<RunSummary[]>([]);
  const [version, setVersion] = useState("");
  const [topic, setTopic] = useState("auto");
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<{ question: string; analysis: string; answer: Answer }[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<{ openai_configured: boolean; model: string; role: string } | null>(null);
  const [quality, setQuality] = useState<QualityRun[]>([]);
  const [sourceData, setSourceData] = useState<unknown>(null);
  useEffect(() => { void connect(); }, []);
  useEffect(() => {
    if (administrative || analysisId) return;
    let active = true;
    Promise.all([allPages<Requisition>("/requisitions"), allPages<RunSummary>("/analyses")]).then(([r, a]) => { if (active) { setProcesses(r); setAnalyses(a); } }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [administrative, analysisId]);

  async function request(path: string, payload?: unknown) {
    const response = await secureFetch(`/api/v1/ai${path}`, { method: payload ? "POST" : "GET", cache: "no-store",
      headers: payload ? { "Content-Type": "application/json" } : {},
      body: payload ? JSON.stringify(payload) : undefined });
    if (!response.ok) { const body = await response.json().catch(() => ({})); throw new Error(typeof body.detail === "string" ? body.detail : `Error HTTP ${response.status}`); }
    return response;
  }
  async function connect() {
    setBusy(true); setError("");
    try { setStatus(await (await request("/status")).json()); if (administrative) setQuality((await (await request("/quality")).json()).items); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function ask(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const answer: Answer = await (await request("/assistant", { question, topic, analysis_id: analysis || null,
        requisition_id: requisition || null, version: version ? Number(version) : null })).json();
      setTurns(items => [...items, { question, analysis, answer }]); setQuestion("");
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function openSource(source: Source, run: string) {
    setError("");
    try {
      const base = `/sources/${run}/versions/${source.evaluation_version}`;
      if (source.kind === "document") {
        const response = await request(`${base}/documents/${encodeURIComponent(source.identifier)}`);
        const url = URL.createObjectURL(await response.blob());
        const link = document.createElement("a"); link.href = `${url}#page=${source.page ?? 1}`; link.target = "_blank"; link.rel = "noopener"; link.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      } else if (source.evaluation_version) { setSourceData(await (await request(base)).json()); }
    } catch (e) { setError((e as Error).message); }
  }
  async function exportRun(id: string, format: string) {
    try { const response = await request(`/quality/${id}?format=${format}`); const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a"); link.href = url; link.download = `${id}.${format}`; link.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setError((e as Error).message); }
  }
  return <section className="space-y-5" aria-label={administrative ? "Calidad de modelos" : "Asistente conversacional"}>
    <div className="panel space-y-3"><p>Pregunte sobre los requisitos, las ofertas o los datos faltantes. Las respuestas citan sus fuentes; no aprueban compras ni envían comunicaciones.</p>
      <p>Acceso mediante la sesión autenticada de ProcureAI.</p>
      <Button variant="outline" onClick={connect} disabled={busy}>Validar identidad</Button>
      {status && <p className="text-sm">Sesión verificada. Asistente de solo lectura, sin llamadas LLM.</p>}
      {administrative && status && <p>Rol: {status.role}. {status.openai_configured ? `Extracción OpenAI configurada: ${status.model}.` : "OpenAI no configurado. La extracción real requiere credenciales en el backend."} Motor determinístico con LangGraph.</p>}
    </div>
    {error && <p role="alert" className="error">{error}</p>}
    {busy && <p role="status">Ejecutando consulta autorizada…</p>}
    {administrative ? <div className="panel space-y-4"><h2 className="text-lg font-semibold">Resultados versionados de evaluación de modelos</h2><p>Los resultados se generan con el runner local y se exportan para comparar modelos y prompts. La etiqueta indica si hubo simulación.</p>
      {!quality.length && <p>No hay resultados disponibles. Se requiere rol administrador.</p>}
      {quality.map(run => <article key={run.id} className="rounded border p-4 space-y-2"><h3>{run.model} · {run.simulated ? "SIMULADO · Sin modelo real" : "REAL · Proveedor externo"}</h3><p>{run.dataset_version} · {run.prompt_version}</p><dl className="grid gap-2 sm:grid-cols-2">{Object.entries(run.summary).filter(([key]) => key !== "by_field").map(([key, value]) => <div key={key}><dt className="text-sm text-slate-500">{metricLabels[key] ?? key}</dt><dd>{value == null ? "Desconocido / no aplicable" : typeof value === "number" ? value.toLocaleString("es", { maximumFractionDigits: 5 }) : String(value)}</dd></div>)}</dl><details><summary>Exactitud desglosada por campo</summary><pre className="overflow-auto text-xs">{JSON.stringify(run.summary.by_field, null, 2)}</pre></details><Button variant="outline" onClick={() => exportRun(run.id, "json")}>Exportar JSON</Button> <Button variant="outline" onClick={() => exportRun(run.id, "csv")}>Exportar CSV</Button></article>)}
    </div> : <>
      <form onSubmit={ask} className="panel grid gap-4 md:grid-cols-2">
        {analysisId ? <p className="md:col-span-2">Consulta vinculada al proceso y al análisis que está viendo.</p> : <><label>Proceso de compra<select value={requisition} onChange={e => { setRequisition(e.target.value); setAnalysis(""); setVersion(""); }}><option value="">Análisis sin requisición</option>{processes.map(r => <option key={r.id} value={r.id}>{r.title}</option>)}</select></label><label>Análisis a consultar<select value={analysis} onChange={e => { setAnalysis(e.target.value); setVersion(""); }}><option value="">{requisition ? "Consultar solo requisitos" : "Seleccione un análisis"}</option>{analyses.filter(a => (a.requisition_id || "") === requisition).map((a, index) => <option key={a.id} value={a.id}>Análisis {index + 1} · {new Date(a.created_at).toLocaleString("es")} · {a.provider === "simulated" ? "Simulado" : "Real · OpenAI"}</option>)}</select></label></>}
        <label>Versión de evaluación (vacía: actual)<input type="number" min="1" value={version} onChange={e => setVersion(e.target.value)} /></label><label>Tipo de consulta<select value={topic} onChange={e => setTopic(e.target.value)}>{topics.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select></label>
        <label className="md:col-span-2">Pregunta<textarea required maxLength={2000} value={question} onChange={e => setQuestion(e.target.value)} placeholder="¿Qué datos faltan en las ofertas?" /></label><Button disabled={busy || !status || (!analysis && !requisition)} type="submit">Consultar asistente</Button>
      </form>
      <div role="log" aria-live="polite" className="space-y-4">{turns.map((turn, index) => <article key={index} className="panel space-y-3"><p className="font-semibold">{turn.question}</p><p>{turn.answer.result.answer}</p><p className="text-sm">Estado: {turn.answer.status === "completed" ? "Completado" : turn.answer.status} · Versión: {turn.answer.result.evaluation_version ?? "Sin evaluación"} · Llamadas IA: {turn.answer.usage.real_calls} · Tokens: {turn.answer.usage.input_tokens ?? "No aplica"} · Costo: {turn.answer.usage.cost_usd ?? "No aplica"}</p>
        {turn.answer.result.data != null && <details><summary>Datos consultados y hallazgos</summary><pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">{JSON.stringify(turn.answer.result.data, null, 2)}</pre></details>}
        <ul className="space-y-2">{turn.answer.result.sources.map((source, i) => <li key={i} className="text-sm">{source.evaluation_version && <Button variant="outline" onClick={() => openSource(source, turn.analysis)}>{source.kind === "document" ? `Documento ${source.identifier} · Página ${source.page}` : `Evaluación citada · v${source.evaluation_version}`}</Button>}{source.quote && <blockquote className="my-2 whitespace-pre-wrap border-l-2 pl-3">{source.quote}</blockquote>}</li>)}</ul>
      </article>)}</div>
      {sourceData != null && <section className="panel"><h2>Evaluación citada</h2><Button variant="outline" onClick={() => setSourceData(null)}>Cerrar fuente</Button><pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">{JSON.stringify(sourceData, null, 2)}</pre></section>}
    </>}
  </section>;
}
