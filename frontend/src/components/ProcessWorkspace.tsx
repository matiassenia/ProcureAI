import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { Analysis, UploadedDocument } from "../types";
import { allPages, stages, type Requisition, type RunSummary } from "../lib/procurement";
import { useUser } from "./Auth";
import { Button } from "./ui/button";
import { DocumentAnalysis } from "./DocumentAnalysis";
import { ReviewWorkspace } from "./ReviewWorkspace";
import { ProcurementAssistant } from "./ProcurementAssistant";
import { ExecutionStatus } from "./ExecutionStatus";

export function ProcessWorkspace({ id, initialStage = 0 }: { id: string; initialStage?: number }) {
  const user = useUser();
  const canProcure = ["ADMIN", "PROCUREMENT"].includes(user.role);
  const canReview = ["ADMIN", "REVIEWER"].includes(user.role);
  const [requisition, setRequisition] = useState<Requisition | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [run, setRun] = useState<Analysis | null>(null);
  const [selected, setSelected] = useState("");
  const [stage, setStage] = useState(initialStage >= 0 && initialStage < stages.length ? initialStage : 0);
  const [inspectOffer, setInspectOffer] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [execution, setExecution] = useState("");
  const [syncError, setSyncError] = useState("");
  useEffect(() => {
    if (!selected) return;
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const [latest, job] = await Promise.all([api<Analysis>(`/analyses/${selected}`), api<{ status: string }>(`/analyses/${selected}/execution`)]);
        if (active) { setRun(latest); setExecution(job.status); if (latest.result) setDocuments(latest.result.documents); setSyncError(""); }
      } catch { if (active) setSyncError("No se pudo actualizar el proceso. Los estados mostrados corresponden a la última consulta disponible."); }
    }, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [selected]);
  useEffect(() => { let active = true; Promise.all([api<Requisition>(`/requisitions/${id}`), allPages<RunSummary>(`/analyses?requisition_id=${id}`)]).then(([r, a]) => { if (active) { setRequisition(r); setRuns(a); setSelected(a[0]?.id ?? ""); setLoaded(true); } }).catch(e => { if (active) setError(e.message); }); return () => { active = false; }; }, [id]);
  useEffect(() => { let active = true; setRun(null); setDocuments([]); setExecution(""); if (selected) Promise.all([api<Analysis>(`/analyses/${selected}`), api<{ documents: UploadedDocument[] }>(`/analyses/${selected}/quality`), api<{ status: string }>(`/analyses/${selected}/execution`)]).then(([r, d, e]) => { if (active) { setRun(r); setDocuments(d.documents); setExecution(e.status); } }).catch(e => { if (active) setError(e.message); }); return () => { active = false; }; }, [selected]);
  const ready = !!run?.result;
  const reviewed = ready && ["reviewed", "recommendation_approved", "recommendation_rejected"].includes(run!.review_state);
  const decided = ready && ["recommendation_approved", "recommendation_rejected"].includes(run!.review_state);
  const next = !selected ? 1 : !ready ? 2 : !reviewed ? stage < 3 ? 3 : 4 : 5;
  const guidance = next === 1
    ? canProcure ? "Cargue las cotizaciones de los proveedores." : "Compras debe cargar las cotizaciones para continuar."
    : next === 2
    ? canProcure ? "Inicie o consulte el procesamiento de las cotizaciones." : "Compras inicia el análisis. Puede consultar su progreso."
    : next === 3
    ? "Compare las ofertas, los datos faltantes y los duplicados antes de la revisión humana."
    : next === 4
    ? canReview ? "Compruebe los originales y sus citas antes de registrar la revisión." : "El evaluador debe validar la evidencia. Puede consultar la comparación."
    : decided ? "La decisión ya está registrada. Consulte los reportes y el historial de la compra."
    : canReview ? "Registre una decisión justificada o consulte los reportes disponibles." : "El evaluador registra la decisión. Los reportes disponibles son de consulta.";
  const statuses = ["Definidos", selected ? `${documents.length} documentos · Ver originales` : "Pendientes", !run ? "Pendiente" : run.status === "failed" ? "Error · requiere atención" : run.status === "cancelled" ? "Cancelado" : ready ? "Completado" : run.status === "running" ? "Procesando" : execution === "not_queued" ? "Preparado para iniciar" : "En cola", ready ? "Disponible" : "Espera al análisis", !ready ? "Espera al análisis" : reviewed ? "Revisado" : run?.review_state === "clarification_required" ? "Requiere aclaración" : "Pendiente del evaluador", decided ? "Decisión registrada" : "Sin decisión"];
  async function execute() { setBusy(true); setError(""); try { setRun(await api<Analysis>(`/analyses/${selected}/execute`, {})); setExecution("pending"); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  if (!requisition) return <div>{error ? <p role="alert" className="error">{error}</p> : <p role="status">Cargando proceso…</p>}</div>;
  return <div className="space-y-5">
    <a className="text-sm text-blue-800 underline" href="#requisitions">← Todos los procesos</a>
    <section className="panel space-y-3"><h2 className="text-xl font-semibold">{requisition.title}</h2><p>Un proceso, seis pasos. Compras prepara las ofertas; el evaluador valida la evidencia y registra la decisión.</p>
      {runs.length > 0 && <label>Análisis del proceso<select value={selected} onChange={e => setSelected(e.target.value)}>{runs.map((r, index) => <option key={r.id} value={r.id}>{index === 0 ? "Más reciente" : "Anterior"} · {new Date(r.created_at).toLocaleString("es")} · {r.provider === "simulated" ? "Simulado" : "Real · OpenAI"}</option>)}</select></label>}
      <span className="badge">{run ? run.provider === "simulated" ? "Extracción simulada · Sin LLM" : "Extracción real · OpenAI" : "Modo de extracción: se elige al cargar las cotizaciones"}</span>
      {loaded && <div className="rounded-lg bg-blue-50 p-4"><strong>Siguiente paso: {stages[next]}</strong><p className="my-2 text-sm">{guidance}</p><Button variant="outline" onClick={() => setStage(next)}>Ir a {stages[next].toLowerCase()}</Button></div>}
    </section>
    <nav aria-label="Etapas del proceso" className="grid grid-cols-2 gap-2 xl:grid-cols-6">{stages.map((name, index) => <button key={name} onClick={() => setStage(index)} aria-current={stage === index ? "step" : undefined} className={`rounded-lg border p-3 text-left focus-visible:outline-blue-700 ${stage === index ? "border-blue-700 bg-blue-50" : "bg-white"}`}><span className="block text-sm font-semibold">{index + 1}. {name}</span><span className="mt-2 block text-xs text-slate-600">{statuses[index]}</span></button>)}</nav>
    {error && <p role="alert" className="error">{error}</p>}
    {syncError && <p role="alert" className="error">{syncError}</p>}
    <h2 className="text-xl font-semibold">{stage + 1}. {stages[stage]}</h2>
    {stage === 0 && <section className="panel space-y-3"><p className="whitespace-pre-wrap">{requisition.description}</p><p className="text-lg font-semibold">Mínimo {requisition.technical_requirement.minimum_power} {requisition.technical_requirement.unit} {requisition.technical_requirement.rating}</p><p>Moneda de comparación: {requisition.comparison_currency}. No se asumen equivalencias entre unidades ni regímenes.</p><Button onClick={() => setStage(1)}>Continuar a cotizaciones</Button><details><summary>Identificación y trazabilidad</summary><p className="break-all text-xs">{id} · {new Date(requisition.created_at).toLocaleString("es")}</p></details></section>}
    {stage === 1 && <>
      <section className="panel space-y-3"><h3 className="font-semibold">Cotizaciones del análisis seleccionado</h3>
        {documents.map(doc => <p key={doc.id}><a className="text-blue-800 underline" href={`/api/v1/documents/${doc.id}/original`}>{doc.original_name} · Descargar original</a></p>)}
        {!selected && <p>Todavía no hay un análisis vinculado a este proceso.</p>}
        {selected && <Button onClick={() => setStage(2)}>Continuar al análisis</Button>}
      </section>
      {canProcure ? <details className="panel" open={!runs.length}><summary className="cursor-pointer font-semibold">Cargar cotizaciones e iniciar un nuevo análisis</summary><div className="mt-4"><DocumentAnalysis requisitionId={id} onReview={analysisId => { setSelected(analysisId); setStage(2); allPages<RunSummary>(`/analyses?requisition_id=${id}`).then(setRuns).catch(e => setError(e.message)); }} /></div></details> : <p className="panel">La carga de cotizaciones corresponde a Compras. Su rol permite consultar los originales y resultados disponibles.</p>}
    </>}
    {stage === 2 && <section className="panel space-y-4">{run ? <><p>{statuses[2]}. El análisis no adjudica la compra.</p>{run.status === "queued" && execution === "not_queued" && canProcure && <Button disabled={busy} onClick={execute}>Iniciar análisis</Button>}{!canProcure && run.status === "queued" && execution === "not_queued" && <p>Compras debe iniciar este análisis.</p>}<ExecutionStatus run={run} onChange={setRun} />{run.error && <p role="alert" className="error">{run.error.message}</p>}{ready && <Button onClick={() => setStage(3)}>Comparar ofertas</Button>}</> : <p>{selected ? "Cargando análisis…" : "Primero, Compras debe cargar cotizaciones."}</p>}</section>}
    {stage >= 3 && (!ready ? <p className="panel">Esta etapa estará disponible cuando el análisis termine correctamente. Consulte el paso 3: Análisis.</p> : <ReviewWorkspace key={`${selected}-${stage}`} id={selected} stage={stage} initialOffer={inspectOffer} onInspectOffer={offer => { setInspectOffer(offer); setStage(4); }} onRunChange={setRun} />)}
    {stage === 3 && ready && <Button onClick={() => setStage(4)}>Continuar a revisión humana</Button>}
    {stage === 4 && ready && <Button variant="outline" onClick={() => setStage(5)}>Ver decisión y reportes</Button>}
    {ready && <details className="panel"><summary className="cursor-pointer font-semibold">Preguntar al asistente sobre este proceso</summary><div className="mt-4"><ProcurementAssistant analysisId={selected} requisitionId={id} /></div></details>}
  </div>;
}
