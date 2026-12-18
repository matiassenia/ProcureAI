import { useEffect, useState } from "react";
import { Button } from "./ui/button";
import { api, type Page } from "../lib/api";
import type { Analysis, AnalysisResult } from "../types";
import { stateLabels, Pagination } from "../App";
import { useUser } from "./Auth";
import { ExecutionStatus, ReportDownloads } from "./ExecutionStatus";

const fields = { power: "Potencia", unit: "Unidad", rating: "Régimen", price: "Precio", currency: "Moneda", delivery_days: "Entrega (días)", warranty_months: "Garantía (meses)" } as const;
type Field = keyof typeof fields;
type Version = { version: number; is_current: boolean; id: string; created_at: string };
type Snapshot = Version & { result: AnalysisResult; report: Record<string, unknown>; drafts: Analysis["drafts"] };
type Review = { id: string; revision: number; evaluation_version: number; kind: string; state: string; reason: string; actor: string; user_id: string | null; created_at: string; changes: Record<string, unknown> };

export function ReviewWorkspace({ id, stage, initialOffer = "", onRunChange, onInspectOffer }: { id: string; stage?: number; initialOffer?: string; onRunChange?: (run: Analysis) => void; onInspectOffer?: (offer: string) => void }) {
  const user = useUser();
  const [run, setRun] = useState<Analysis | null>(null);
  const [versions, setVersions] = useState<Page<Version> | null>(null);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [original, setOriginal] = useState<Snapshot | null>(null);
  const [history, setHistory] = useState<Page<Review> | null>(null);
  const [historyOffset, setHistoryOffset] = useState(0);
  const [versionOffset, setVersionOffset] = useState(0);
  const [differences, setDifferences] = useState<Record<string, string | null>>({});
  const [selectedOffer, setSelectedOffer] = useState(initialOffer);
  const [field, setField] = useState<Field>("power");
  const [origin, setOrigin] = useState("confirmed");
  const [value, setValue] = useState("");
  const [quote, setQuote] = useState("");
  const [page, setPage] = useState(1);
  const [reason, setReason] = useState("");
  const [decision, setDecision] = useState("reviewed");
  const [decisionReason, setDecisionReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const [reportOpen, setReportOpen] = useState(false);
  const [externalChange, setExternalChange] = useState(false);
  async function load() {
    setLoading(true); setError(""); setSnapshot(null); setReportOpen(false); setExternalChange(false);
    try {
      const next = await api<Analysis>(`/analyses/${id}`); setRun(next); onRunChange?.(next);
      if (!next.result) return;
      const [v, h, o, d] = await Promise.all([
        api<Page<Version>>(`/analyses/${id}/versions?limit=20&offset=${versionOffset}`),
        api<Page<Review>>(`/analyses/${id}/reviews?limit=20&offset=${historyOffset}`),
        api<Snapshot>(`/analyses/${id}/versions/1`),
        api<{ differences: Record<string, string | null> }>(`/analyses/${id}/comparison`),
      ]);
      setVersions(v); setHistory(h); setOriginal(o); setDifferences(d.differences);
      const current = await api<Page<Version>>(`/analyses/${id}/versions?limit=1`);
      setSnapshot(await api<Snapshot>(`/analyses/${id}/versions/${current.items[0].version}`));
      setSelectedOffer(current => current || next.result!.offers[0].id);
    } catch (e) { setError((e as Error).message); } finally { setLoading(false); }
  }
  useEffect(() => { void load(); }, [id, historyOffset, versionOffset]);
  useEffect(() => {
    if (!run || busy || loading) return;
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const latest = await api<Analysis>(`/analyses/${id}`);
        if (active && latest.revision !== run.revision) {
          setExternalChange(true);
          const current = await api<Page<Version>>(`/analyses/${id}/versions?limit=1`);
          if (active) setSnapshot(previous => previous ? { ...previous, is_current: previous.version === current.items[0]?.version } : null);
        }
      } catch { if (active) setError("No se pudo comprobar si hay revisiones nuevas. Recargue antes de guardar."); }
    }, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [id, run?.revision, busy, loading]);
  const result = snapshot?.result;
  const offer = result?.offers.find(item => item.id === selectedOffer);
  const originalOffer = original?.result.offers.find(item => item.id === selectedOffer);
  const editable = ["ADMIN", "REVIEWER"].includes(user.role) && !!snapshot?.is_current && !externalChange && !loading && !busy;
  useEffect(() => {
    const item = offer?.[field]; setValue(item ? String(item.value) : "");
    setQuote(item?.source?.quote ?? ""); setPage(item?.source?.page ?? 1);
    setOrigin(item?.source ? "confirmed" : "manual"); setReason("");
  }, [selectedOffer, field, snapshot?.version]);
  async function mutate(path: string, payload: unknown) {
    setBusy(true); setError(""); setNotice("");
    try { await api(`/analyses/${id}/${path}`, payload); await load(); setNotice("Revisión guardada con su identidad autenticada."); setDecisionReason(""); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function changeVersion(version: number) {
    setBusy(true); setError(""); setReportOpen(false);
    try { setSnapshot(await api<Snapshot>(`/analyses/${id}/versions/${version}`)); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  if (loading && !run) return <p role="status">Cargando evaluación y trazabilidad…</p>;
  return <div className="space-y-6">
    {error && <p role="alert" className="error">{error} <Button variant="outline" onClick={load}>Recargar versión actual</Button></p>}
    {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900">{notice}</p>}
    {externalChange && <p role="alert" className="error">Existe una revisión más reciente. Recargue la versión actual para editar; se conservó su formulario local.</p>}
    {run && <section className="panel"><p><span className="badge">{stateLabels[run.review_state]}</span> · {stateLabels[run.status]}</p><p className="mt-2 text-sm">Extracción {run.provider === "simulated" ? "simulada · Sin LLM" : "real · OpenAI"} · Revisión {run.revision}</p><p className="mt-2 text-xs text-slate-500">Las decisiones quedan vinculadas al usuario autenticado. Una aprobación no crea una orden de compra.</p><details className="mt-3 text-xs"><summary className="cursor-pointer">Identificación técnica</summary><p className="break-all font-mono">{id}</p></details>{run.error && <p role="alert" className="error">{run.error.message} ({run.error.code}). Compras puede crear un nuevo análisis desde Cotizaciones.</p>}{["queued", "running"].includes(run.status) && <Button onClick={load}>Actualizar procesamiento</Button>}</section>}
    {run && <details open={stage === undefined || !run.result}><summary className="cursor-pointer text-sm font-medium">Procesamiento y calidad documental</summary><ExecutionStatus run={run} onChange={next => { setRun(next); if (next.result && !snapshot) void load(); }} /></details>}
    {snapshot && stage !== undefined && <p className="panel">Evaluación v{snapshot.version} · {snapshot.is_current ? "Versión actual" : "Histórica / obsoleta · Solo lectura"}. Las acciones y los reportes corresponden a esta versión.</p>}
    {stage !== undefined && !["ADMIN", "REVIEWER"].includes(user.role) && stage >= 4 && <p className="panel">La validación y la decisión requieren un evaluador (rol REVIEWER) o Administración. Su rol permite consultar la evidencia, las versiones y los reportes.</p>}
    {snapshot && (stage === undefined || stage === 5) && <div className="flex flex-wrap gap-3"><ReportDownloads id={id} version={snapshot.version} /></div>}
    {snapshot && result && <>
      <div className="space-y-6" hidden={stage !== undefined && stage !== 3}>
      {stage === 3 && <p className="text-sm text-slate-600">Seleccione una oferta para comprobar su evidencia. En pantallas pequeñas, deslice la tabla horizontalmente para ver todas las columnas.</p>}
      <section className="panel space-y-3"><div className="flex flex-wrap items-center gap-3"><h2 className="text-lg font-semibold">Evaluación v{snapshot.version}</h2><span className={`badge ${snapshot.is_current ? "success" : ""}`}>{snapshot.is_current ? "Versión actual" : "Histórica / obsoleta · Solo lectura"}</span><Button variant="outline" disabled={busy} onClick={load}>Recargar versión actual</Button></div><p>Recomendación para revisión: <strong>{result.evaluation.recommended_offer_id ?? "Sin ofertas comparables"}</strong></p><p className="text-sm">Requisito: ≥ {result.requirement.minimum_power} {result.requirement.unit} {result.requirement.rating}. Ranking por precio/plazo: {result.evaluation.ranking.join(" → ") || "Sin ranking"}.</p><p className="text-xs text-slate-500">{result.exchange_rates.length ? "Tasa ficticia explícita del caso: 1 EUR = 1,10 USD; fuente scenario.txt." : "Requisito de requisición. Sin tasas de cambio ficticias."}</p></section>
      <section className="panel" aria-label="Comparador avanzado"><h2 className="mb-4 text-lg font-semibold">Comparador de proveedores</h2><div className="overflow-x-auto"><table><thead><tr>{["Oferta / evidencia", "Potencia / régimen", "Precio original", "Normalizado USD", "Diferencia USD vs. recomendada", "Entrega", "Garantía", "Elegibilidad", "Duplicado", "Faltantes"].map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{result.evaluation.results.map(item => {
        const o = result.offers.find(o => o.id === item.offer_id)!;
        return <tr key={o.id}><th scope="row"><button className="text-blue-800 underline" onClick={() => { setSelectedOffer(o.id); if (onInspectOffer) onInspectOffer(o.id); else document.getElementById("review-fields")?.scrollIntoView(); }}>Oferta {o.id}</button></th><td>{o.power?.value ?? "—"} {o.unit?.value} {o.rating?.value}</td><td>{o.currency?.value ?? "—"} {o.price?.value ?? "No indicado"}</td><td>{item.normalized_price_usd ?? "No comparable"}</td><td>{snapshot.is_current ? differences[o.id] ?? "No comparable" : "Consultar comparación de esta versión en reporte"}</td><td>{o.delivery_days?.value ?? "No indicado"}</td><td>{o.warranty_months?.value ?? "No indicada"}</td><td>{item.technical_status === "eligible" ? "Cumple" : item.technical_status === "ineligible" ? "No cumple" : "Requiere aclaración"}</td><td>{item.duplicate_of ?? "No"}</td><td>{item.missing_fields.map(key => fields[key as Field]).join(", ") || "Ninguno"}</td></tr>;
      })}</tbody></table></div></section>
      </div>
      <div hidden={stage !== undefined && stage !== 4}>
      <section id="review-fields" className="grid items-start gap-5 xl:grid-cols-2" aria-label="Revisión documental dividida">
        <article className="panel space-y-4 xl:sticky xl:top-5"><h2 className="text-lg font-semibold">Documento original y evidencia</h2><label>Oferta<select value={selectedOffer} onChange={e => setSelectedOffer(e.target.value)}>{result.offers.map(o => <option key={o.id}>{o.id}</option>)}</select></label>{offer && <><p className="break-all font-mono text-xs">SHA-256: {offer.document_sha256}</p><a className="text-sm text-blue-800 underline" href={`/api/v1/documents/${offer.document_id}/original`} download>Descargar original sin modificaciones</a><label>Página del original<input type="number" min={1} max={50} value={page} onChange={e => setPage(Math.max(1, Number(e.target.value)))} /></label><iframe title={`Original oferta ${offer.id}, página ${page}`} key={`${offer.id}-${page}`} className="h-[32rem] w-full rounded border bg-slate-100" sandbox="allow-same-origin" src={`/api/v1/documents/${offer.document_id}/original?inline=true#page=${page}`} /><p className="text-xs text-slate-500">PDF: página indicada en el visor. TXT: página lógica 1. Si el navegador no muestra el PDF, descargue el original.</p>{offer[field]?.source ? <blockquote className="whitespace-pre-wrap border-l-4 border-blue-200 pl-3 text-sm">«{offer[field]?.source?.quote}»<footer className="mt-2 text-xs">Página {offer[field]?.source?.page} · {offer[field]?.origin === "confirmed" ? "Confirmado documentalmente" : "Extraído"}</footer></blockquote> : <p className="badge">{offer[field] ? "Dato manual: sin evidencia documental" : "Dato ausente"}</p>}</>}</article>
        <article className="panel space-y-4"><h2 className="text-lg font-semibold">Campos extraídos y corrección</h2>{result.evaluation.results.find(item => item.offer_id === selectedOffer)?.reasons.map(text => <p key={text} className="rounded bg-amber-50 p-2 text-sm text-amber-900">{text}</p>)}<div className="overflow-x-auto"><table aria-label="Valores originales y actuales"><thead><tr><th>Campo</th><th>Original extraído</th><th>Actual / procedencia</th></tr></thead><tbody>{Object.entries(fields).map(([key, label]) => { const v = offer?.[key as Field]; return <tr key={key}><th scope="row"><button className="text-blue-800 underline" onClick={() => setField(key as Field)}>{label}</button></th><td>{String(originalOffer?.[key as Field]?.value ?? "No indicado")}</td><td>{String(v?.value ?? "No indicado")} · {v ? v.origin === "manual" ? "Manual" : v.origin === "confirmed" ? "Confirmado" : "Extraído" : "Ausente"}</td></tr>; })}</tbody></table></div>
          <form className="space-y-3" onSubmit={event => { event.preventDefault(); void mutate("corrections", { expected_revision: run!.revision, offer_id: selectedOffer, field, origin, value: value === "" ? null : value, evidence: origin === "confirmed" ? { value, page, quote } : null, reason }); }}>
            <label>Campo a revisar<select value={field} onChange={e => setField(e.target.value as Field)}>{Object.entries(fields).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
            <label>Procedencia<select value={origin} onChange={e => setOrigin(e.target.value)}><option value="confirmed">Confirmado con evidencia documental</option><option value="manual">Aportado manualmente, sin evidencia</option></select></label>
            <label>Valor corregido<input value={value} maxLength={100} required={origin === "confirmed"} onChange={e => setValue(e.target.value)} /></label><p className="text-xs text-slate-500">Decimal con punto. Valor vacío en modo manual elimina el dato actual, conservando el original.</p>
            {origin === "confirmed" && <label>Cita textual exacta<textarea value={quote} required onChange={e => setQuote(e.target.value)} /></label>}
            <label>Motivo de corrección<textarea value={reason} minLength={3} maxLength={4000} required onChange={e => setReason(e.target.value)} /></label>
            <Button type="submit" disabled={!editable}>{busy ? "Guardando…" : "Guardar corrección y reevaluar"}</Button>
          </form>
        </article>
      </section>
      </div>
      <div hidden={stage !== undefined && stage < 4} className="space-y-6">
      <section className="panel"><h2 className="mb-4 text-lg font-semibold">{stage === 4 ? "Registrar revisión humana" : "Decisión humana"}</h2><form className="grid gap-4 md:grid-cols-2" onSubmit={event => { event.preventDefault(); void mutate("decisions", { expected_revision: run!.revision, state: decision, reason: decisionReason }); }}><label>Estado de decisión<select value={decision} onChange={e => setDecision(e.target.value)}>{Object.entries(stateLabels).slice(0, stage === 4 ? 3 : 5).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label><label>Justificación de decisión<textarea required minLength={3} maxLength={4000} value={decisionReason} onChange={e => setDecisionReason(e.target.value)} /></label><Button type="submit" disabled={!editable}>Registrar decisión</Button></form><p className="mt-3 text-xs text-slate-500">Para aprobar, registre primero «Revisado». Una corrección posterior vuelve a «Pendiente de revisión».</p></section>
      </div>
      <div hidden={stage !== undefined && stage !== 5}>
      <section className="panel space-y-4"><h2 className="text-lg font-semibold">Reportes y consultas · v{snapshot.version}</h2><p className="text-sm">{snapshot.is_current ? "Artefactos de la evaluación actual" : "Artefactos históricos / obsoletos"} · Borradores no enviados.</p><div className="flex flex-wrap gap-3"><Button variant="outline" onClick={() => setReportOpen(!reportOpen)}>Consultar reporte versionado</Button><Button variant="outline" asChild><a download href={`/api/v1/analyses/${id}/report?download=true&version=${snapshot.version}`}>Descargar reporte TXT</a></Button><Button variant="outline" asChild><a download href={`/api/v1/analyses/${id}/drafts?download=true&version=${snapshot.version}`}>Descargar consultas TXT</a></Button></div>{reportOpen && <pre className="max-h-96 overflow-auto rounded bg-slate-50 p-3 text-xs">{JSON.stringify(snapshot.report, null, 2)}</pre>}{!snapshot.drafts.length && <p className="empty">No se necesitan consultas para estos hallazgos.</p>}{snapshot.drafts.map(draft => <article key={draft.offer_id} className="rounded-lg border border-amber-200 p-4"><h3 className="font-medium">{draft.subject}</h3><pre className="my-3 whitespace-pre-wrap font-sans text-sm">{draft.body}</pre><Button variant="outline" onClick={async () => { try { await navigator.clipboard.writeText(draft.subject + "\n" + draft.body); setNotice("Borrador copiado. No enviado."); } catch { setError("No se pudo copiar. Puede descargar el borrador TXT."); } }}>Copiar borrador {draft.offer_id}</Button></article>)}</section>
      </div>
      <details className="panel space-y-4" open={stage === undefined}><summary className="cursor-pointer font-semibold">Versiones, historial y auditoría</summary>
      <section className="panel space-y-3"><h2 className="text-lg font-semibold">Versiones anteriores de evaluación y reportes</h2>{versions?.items.map(v => <Button className="mr-2" variant="outline" key={v.version} onClick={() => changeVersion(v.version)} disabled={busy}>Ver versión {v.version}{v.is_current ? " · Actual" : " · Histórica"}</Button>)}<Pagination offset={versionOffset} total={versions?.total ?? 0} onChange={setVersionOffset} /></section>
      <section className="panel space-y-4" aria-label="Historial de revisión"><h2 className="text-lg font-semibold">Historial de decisiones y correcciones</h2>{!history?.items.length && <p className="empty">Todavía no hay revisiones humanas.</p>}{history?.items.map(item => <article className="rounded-lg border p-4" key={item.id}><h3 className="font-medium">Revisión {item.revision} · {item.kind === "correction" ? "Corrección" : stateLabels[item.state]} · Evaluación v{item.evaluation_version}</h3><p className="my-2 whitespace-pre-wrap text-sm">{item.reason}</p><p className="break-all text-xs text-slate-500">{item.id} · {new Date(item.created_at).toLocaleString("es")} · {item.user_id ? `Usuario autenticado: ${item.user_id}` : "Entorno de desarrollo histórico (sin autenticación)"}</p><details className="mt-2"><summary className="cursor-pointer text-sm text-blue-800">Trazabilidad: original, anterior, corregido y evidencia</summary><pre className="mt-3 overflow-auto text-xs">{JSON.stringify(item.changes, null, 2)}</pre></details></article>)}<Pagination offset={historyOffset} total={history?.total ?? 0} onChange={setHistoryOffset} /></section>
      </details>
    </>}
  </div>;
}
