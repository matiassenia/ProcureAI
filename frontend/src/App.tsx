import { useEffect, useState } from "react";
import { LayoutDashboard, ClipboardList, Layers3, Menu, MessageSquare, Settings } from "lucide-react";
import { Button } from "./components/ui/button";
import Demo from "./components/Demo";
import { DocumentAnalysis } from "./components/DocumentAnalysis";
import { ReviewWorkspace } from "./components/ReviewWorkspace";
import { ProcurementAssistant } from "./components/ProcurementAssistant";
import { api, type Page } from "./lib/api";
import { useUser } from "./components/Auth";
import { EvaluatorGuide } from "./components/EvaluatorGuide";
import { ProcessWorkspace } from "./components/ProcessWorkspace";
import { allPages, roleLabels, type Requisition, type RunSummary } from "./lib/procurement";

export const stateLabels: Record<string, string> = { pending_review: "Pendiente de revisión", clarification_required: "Requiere aclaración", reviewed: "Revisado", recommendation_approved: "Recomendación aprobada", recommendation_rejected: "Recomendación rechazada", queued: "Preparado para iniciar / en cola", running: "Procesando", failed: "Error de procesamiento", pending_human_review: "Procesado", open: "Abierta", cancelled: "Cancelado" };
const navigation = [["dashboard", "Inicio", LayoutDashboard], ["requisitions", "Procesos de compra", ClipboardList], ["assistant", "Asistente", MessageSquare]] as const;
export default function App() {
  const user = useUser();
  const canProcure = ["ADMIN", "PROCUREMENT"].includes(user.role);
  const [route, setRoute] = useState(location.hash.slice(1) || "dashboard");
  const [menu, setMenu] = useState(false);
  const [metrics, setMetrics] = useState<Record<string, number> | null>(null);
  const [requisitions, setRequisitions] = useState<Page<Requisition> | null>(null);
  const [runs, setRuns] = useState<Page<RunSummary> | null>(null);
  const [offset, setOffset] = useState(0);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [saving, setSaving] = useState(false);
  const [processOptions, setProcessOptions] = useState<Requisition[]>([]);
  useEffect(() => { if (route !== "documents") return; let active = true; allPages<Requisition>("/requisitions").then(items => { if (active) setProcessOptions(items); }).catch(e => { if (active) setError(e.message); }); return () => { active = false; }; }, [route]);
  useEffect(() => { const onHash = () => { setRoute(location.hash.slice(1) || "dashboard"); setOffset(0); setMenu(false); }; window.addEventListener("hashchange", onHash); return () => window.removeEventListener("hashchange", onHash); }, []);
  useEffect(() => {
    let active = true;
    setLoading(true); setError("");
    Promise.all([api<Record<string, number>>("/dashboard"), api<Page<Requisition>>(`/requisitions?limit=20&offset=${offset}&q=${encodeURIComponent(query)}`), api<Page<RunSummary>>(`/analyses?limit=20&offset=${offset}${filter ? `&review_state=${filter}` : ""}`)])
      .then(([m, r, a]) => { if (active) { setMetrics(m); setRequisitions(r); setRuns(a); } }).catch(e => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [route, offset, query, filter, refresh]);
  const processId = route.startsWith("process/") ? route.split("/")[1] : null;
  const reviewId = route.startsWith("review/") ? route.split("/")[1] : null;
  const openReview = (id: string) => { location.hash = `review/${id}`; };
  async function createRequisition(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError("");
    try { const created = await api<Requisition>("/requisitions", Object.fromEntries(new FormData(event.currentTarget))); location.hash = `process/${created.id}`; }
    catch (e) { setError((e as Error).message); } finally { setSaving(false); }
  }
  const title = processId ? "Proceso de compra" : reviewId ? "Evaluación y trazabilidad" : navigation.find(item => item[0] === route)?.[1] ?? ({ documents: "Carga documental", evaluations: "Análisis anteriores", history: "Historial de decisiones", reports: "Reportes y consultas", quality: "Calidad de IA", demo: "Laboratorio de fixtures" }[route] ?? "Inicio");
  const processList = <section className="panel space-y-4" aria-label="Procesos de compra"><div className="flex flex-wrap justify-between gap-3"><h2 className="text-lg font-semibold">Seleccione un proceso para continuar</h2><label>Buscar por nombre<input value={query} placeholder="Nombre de la compra" onChange={e => { setQuery(e.target.value); setOffset(0); }} /></label></div>{requisitions?.items.map(r => <article className="rounded-lg border p-4" key={r.id}><div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-semibold">{r.title}</h3><p className="mt-1 text-sm text-slate-600">Mínimo {r.technical_requirement.minimum_power} {r.technical_requirement.unit} {r.technical_requirement.rating} · {r.comparison_currency}</p></div><Button asChild><a href={`#process/${r.id}`}>Abrir proceso</a></Button></div></article>)}{!loading && !requisitions?.items.length && <p className="empty">{query ? "No hay procesos con ese nombre. Pruebe otra búsqueda." : canProcure ? "Comience creando una requisición con los requisitos de la compra." : "Compras debe crear una requisición para comenzar. Aquí podrá consultar el proceso y sus evidencias."}</p>}<Pagination offset={offset} total={requisitions?.total ?? 0} onChange={setOffset} /></section>;
  const analysisList = <section className="panel space-y-4"><h2 className="text-lg font-semibold">Análisis anteriores y sin requisición</h2><p className="text-sm">Se conservan las evaluaciones históricas, sus originales, versiones, decisiones y reportes.</p>{runs?.items.map((r, index) => <article key={r.id} className="flex flex-wrap items-center justify-between gap-3 rounded border p-4"><div><p>Análisis {offset + index + 1} · {new Date(r.created_at).toLocaleString("es")}</p><p className="text-sm">{stateLabels[r.status]} · {stateLabels[r.review_state]}</p><span className="badge">{r.provider === "simulated" ? "Simulado · Sin LLM" : "Real · OpenAI"}</span></div><Button variant="outline" onClick={() => openReview(r.id)}>Abrir evaluación</Button></article>)}<Pagination offset={offset} total={runs?.total ?? 0} onChange={setOffset} /></section>;
  const archiveMetrics = <details className="panel"><summary className="cursor-pointer font-semibold">Indicadores del archivo</summary><dl className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{[["requisitions", "Requisiciones"], ["documents", "Documentos cargados"], ["pending_review", "Pendientes de revisión"], ["processing", "Preparados o en procesamiento"], ["approved", "Recomendaciones aprobadas"], ["failed", "Análisis con error"]].map(([key, label]) => <div key={key}><dt className="text-sm text-slate-600">{label}</dt><dd className="text-2xl font-semibold">{metrics?.[key] ?? "—"}</dd></div>)}</dl></details>;
  return <div className="min-h-screen bg-slate-50 text-slate-900">
    <a href="#main-content" onClick={event => { event.preventDefault(); document.getElementById("main-content")?.focus(); }} className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:bg-white focus:p-4">Saltar al contenido</a>
    <aside className="border-b border-slate-700 bg-slate-950 text-slate-200 lg:fixed lg:inset-y-0 lg:w-64 lg:overflow-y-auto" aria-label="Navegación principal">
      <div className="flex items-center justify-between p-6"><a href="#dashboard" className="flex items-center gap-3 text-xl font-bold text-white"><Layers3 aria-hidden />ProcureAI</a><Button variant="outline" className="text-slate-900 lg:hidden" aria-expanded={menu} aria-label="Abrir navegación" onClick={() => setMenu(!menu)}><Menu /></Button></div>
      <nav className={`${menu ? "block" : "hidden"} space-y-2 px-3 pb-5 lg:block`}>{navigation.map(([key, label, Icon]) => <a key={key} href={`#${key}`} aria-current={route === key || key === "requisitions" && !!processId ? "page" : undefined} className={`flex items-center gap-3 rounded-lg px-4 py-3 text-sm hover:bg-slate-800 ${route === key || key === "requisitions" && processId ? "bg-blue-900 text-white" : ""}`}><Icon size={18} aria-hidden />{label}</a>)}
        <details className="px-4 py-3 text-sm"><summary className="cursor-pointer"><Settings className="mr-2 inline" size={16} />Herramientas y archivo</summary><div className="mt-3 space-y-3"><a className="block" href="#evaluations">Análisis anteriores</a><a className="block" href="#history">Historial de decisiones</a><a className="block" href="#reports">Reportes y consultas</a>{canProcure && <><a className="block" href="#documents">Carga documental independiente</a><a className="block" href="#demo">Laboratorio de fixtures</a></>}{user.role === "ADMIN" && <a className="block" href="#quality">Calidad de IA</a>}</div></details>
      </nav><p className="hidden px-7 py-6 text-xs leading-6 text-slate-400 lg:block">Compras con evidencia<br />Revisión humana y trazabilidad</p>
    </aside>
    <div className="lg:ml-64"><header className="flex flex-wrap items-center justify-between gap-3 border-b bg-white px-6 py-5"><p className="text-sm text-slate-500">Gestión de compras / {title}</p><span className="badge">{user.username} · {roleLabels[user.role]}</span></header>
      <main id="main-content" className="mx-auto max-w-screen-2xl space-y-6 p-4 sm:p-8" tabIndex={-1}>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {error && <div role="alert" className="error">{error} <Button variant="outline" onClick={() => setRefresh(n => n + 1)}>Reintentar</Button></div>}
        {loading && <p role="status">Cargando datos…</p>}
        {route === "dashboard" && <><section className="rounded-xl bg-blue-950 p-6 text-white"><h2 className="text-2xl font-semibold">De los requisitos a una decisión con evidencia</h2><p className="my-3 max-w-3xl">Abra una compra, cargue sus cotizaciones y compare los resultados. El evaluador verifica los originales y registra una decisión justificada.</p><p className="mb-5 text-sm text-blue-100">Requisitos → Cotizaciones → Análisis → Comparación → Revisión humana → Decisión y reportes</p><Button variant="outline" className="text-slate-900" asChild><a href="#requisitions">{canProcure ? "Ver o crear un proceso de compra" : "Ver procesos de compra"}</a></Button></section><section aria-label="Indicadores reales" className="grid gap-3 sm:grid-cols-3">{[["requisitions", "Procesos de compra"], ["pending_review", "Esperan revisión humana"], ["processing", "Preparados o en procesamiento"]].map(([key, label]) => <div className="panel" key={key}><p className="text-sm text-slate-600">{label}</p><p className="mt-2 text-2xl font-semibold">{metrics?.[key] ?? "—"}</p></div>)}</section><EvaluatorGuide />{processList}</>}
        {route === "requisitions" && <>{canProcure && <details className="panel"><summary className="cursor-pointer text-lg font-semibold">Crear un proceso de compra</summary><p className="my-3 text-sm">Primero defina qué necesita. Después podrá incorporar las cotizaciones.</p><form onSubmit={createRequisition} className="grid gap-4 md:grid-cols-2"><label>Título<input name="title" required minLength={3} maxLength={200} /></label><label>Moneda de comparación<select name="comparison_currency"><option>USD</option></select></label><label className="md:col-span-2">Descripción<textarea name="description" required maxLength={10000} /></label><label>Potencia mínima<input name="minimum_power" required inputMode="decimal" pattern="[0-9]+(\.[0-9]+)?" /></label><label>Unidad<select name="unit"><option>kW</option><option>kVA</option></select></label><label>Régimen<select name="rating"><option>COP</option><option>PRP</option></select></label><Button disabled={saving} type="submit">{saving ? "Guardando…" : "Crear requisición"}</Button></form><p className="mt-3 text-xs text-slate-500">Requisito manual. Comparación en USD; no se aplican tasas ficticias a las nuevas requisiciones.</p></details>}{!canProcure && <p>Compras prepara requisitos y cotizaciones. {user.role === "AUDITOR" ? "Auditoría consulta los resultados y su trazabilidad." : "El evaluador revisa la evidencia y registra las decisiones."}</p>}{processList}</>}
        {processId && <ProcessWorkspace key={route} id={processId} initialStage={Number(route.split("/")[2]) || 0} />}
        {route === "documents" && (canProcure ? <><section className="panel"><p className="mb-3">Para mantener la compra organizada, recomendamos cargar las cotizaciones desde su proceso.</p><label>Requisición para el análisis<select value={selected} onChange={e => setSelected(e.target.value)}><option value="">Caso ficticio del generador · Sin requisición</option>{processOptions.map(r => <option key={r.id} value={r.id}>{r.title}</option>)}</select></label></section><DocumentAnalysis key={selected} requisitionId={selected} onReview={openReview} /></> : <p>La carga requiere rol Compras o Administración. Puede consultar los procesos existentes.</p>)}
        {["evaluations", "history", "reports"].includes(route) && <>{archiveMetrics}<section className="panel"><label>Estado de revisión<select value={filter} onChange={e => { setFilter(e.target.value); setOffset(0); }}><option value="">Todos</option>{Object.entries(stateLabels).slice(0, 5).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label></section>{analysisList}</>}
        {reviewId && <ReviewWorkspace key={reviewId} id={reviewId} />}
        {route === "demo" && (canProcure ? <Demo /> : <p>Ejecutar fixtures requiere rol Compras o Administración.</p>)}
        {route === "assistant" && <ProcurementAssistant />}
        {route === "quality" && (user.role === "ADMIN" ? <ProcurementAssistant key="quality" administrative /> : <p>Se requiere rol Administración.</p>)}
      </main>
    </div>
  </div>;
}
export function Pagination({ offset, total, onChange }: { offset: number; total: number; onChange: (value: number) => void }) {
  return <div className="flex flex-wrap items-center gap-3 text-sm"><Button variant="outline" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - 20))}>Anterior</Button><span>{total ? `${offset + 1}–${Math.min(offset + 20, total)} de ${total}` : "0 resultados"}</span><Button variant="outline" disabled={offset + 20 >= total} onClick={() => onChange(offset + 20)}>Siguiente</Button></div>;
}
