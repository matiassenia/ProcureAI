import { useEffect, useState } from "react";
import { LayoutDashboard, ClipboardList, FileUp, GitCompareArrows, History, FileText, Layers3, Menu } from "lucide-react";
import { Button } from "./components/ui/button";
import Demo from "./components/Demo";
import { DocumentAnalysis } from "./components/DocumentAnalysis";
import { ReviewWorkspace } from "./components/ReviewWorkspace";
import { ProcurementAssistant } from "./components/ProcurementAssistant";
import { api, type Page } from "./lib/api";
import { useUser } from "./components/Auth";

type Requisition = { id: string; title: string; description: string; status: string; created_at: string; technical_requirement: { minimum_power: string; unit: string; rating: string }; comparison_currency: string };
type Run = { id: string; status: string; review_state: string; created_at: string; provider: string };
const navigation = [ ["dashboard", "Dashboard", LayoutDashboard], ["requisitions", "Requisiciones", ClipboardList], ["documents", "Documentos", FileUp], ["evaluations", "Evaluaciones", GitCompareArrows], ["history", "Historial de decisiones", History], ["reports", "Reportes y consultas", FileText], ["assistant", "Asistente de procura", FileText], ["quality", "Calidad de IA", GitCompareArrows], ["demo", "Demo fixtures", Layers3] ] as const;
export const stateLabels: Record<string, string> = { pending_review: "Pendiente de revisión", clarification_required: "Requiere aclaración", reviewed: "Revisado", recommendation_approved: "Recomendación aprobada", recommendation_rejected: "Recomendación rechazada", queued: "En cola", running: "Procesando", failed: "Error de procesamiento", pending_human_review: "Procesado", open: "Abierta", cancelled: "Cancelado" };

export default function App() {
  const user = useUser();
  const canProcure = ["ADMIN", "PROCUREMENT"].includes(user.role);
  const [route, setRoute] = useState(location.hash.slice(1) || "dashboard");
  const [menu, setMenu] = useState(false);
  const [metrics, setMetrics] = useState<Record<string, number> | null>(null);
  const [requisitions, setRequisitions] = useState<Page<Requisition> | null>(null);
  const [runs, setRuns] = useState<Page<Run> | null>(null);
  const [offset, setOffset] = useState(0);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [saving, setSaving] = useState(false);
  useEffect(() => { const onHash = () => { setRoute(location.hash.slice(1) || "dashboard"); setOffset(0); setMenu(false); }; window.addEventListener("hashchange", onHash); return () => window.removeEventListener("hashchange", onHash); }, []);
  const reviewId = route.startsWith("review/") ? route.split("/")[1] : null;
  useEffect(() => {
    let active = true;
    setLoading(true); setError("");
    Promise.all([
      api<Record<string, number>>("/dashboard"),
      api<Page<Requisition>>(`/requisitions?limit=20&offset=${route === "requisitions" ? offset : 0}&q=${encodeURIComponent(query)}`),
      api<Page<Run>>(`/analyses?limit=20&offset=${route === "requisitions" ? 0 : offset}${filter ? `&review_state=${filter}` : ""}`),
    ]).then(([m, r, a]) => { if (active) { setMetrics(m); setRequisitions(r); setRuns(a); } }).catch(e => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [route, offset, query, filter, refresh]);
  const openReview = (id: string) => { location.hash = `review/${id}`; };
  async function createRequisition(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError("");
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    try { const created = await api<Requisition>("/requisitions", values); setSelected(created.id); form.reset(); setRefresh(n => n + 1); }
    catch (e) { setError((e as Error).message); } finally { setSaving(false); }
  }
  const title = navigation.find(item => item[0] === route)?.[1] ?? "Revisión de evaluación";
  const list = <section className="panel space-y-4" aria-label="Listado de evaluaciones">
    <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">Evaluaciones persistidas</h2><label>Estado de revisión<select value={filter} onChange={e => { setFilter(e.target.value); setOffset(0); }}><option value="">Todos</option>{Object.entries(stateLabels).slice(0, 5).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label></div>
    {!runs?.items.length ? <p className="empty">No hay evaluaciones para este filtro. Cargue documentos para comenzar.</p> : <div className="overflow-x-auto"><table><thead><tr><th>Evaluación / fecha</th><th>Extracción</th><th>Procesamiento</th><th>Revisión</th><th>Detalle</th></tr></thead><tbody>{runs.items.map(run => <tr key={run.id}><td><span className="block font-mono text-xs">{run.id}</span>{new Date(run.created_at).toLocaleString("es")}</td><td>{run.provider === "simulated" ? "Simulado · Sin IA" : "OpenAI"}</td><td>{stateLabels[run.status]}</td><td><span className={`badge ${run.review_state === "recommendation_approved" ? "success" : ""}`}>{stateLabels[run.review_state]}</span></td><td><Button variant="outline" onClick={() => openReview(run.id)}>Abrir evaluación</Button></td></tr>)}</tbody></table></div>}
    <Pagination offset={offset} total={runs?.total ?? 0} onChange={setOffset} />
  </section>;
  return <div className="min-h-screen bg-slate-50 text-slate-900">
    <a href="#main-content" onClick={event => { event.preventDefault(); document.getElementById("main-content")?.focus(); }} className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:bg-white focus:p-4">Saltar al contenido</a>
    <aside className="border-b border-slate-700 bg-slate-950 text-slate-200 lg:fixed lg:inset-y-0 lg:w-64" aria-label="Navegación principal">
      <div className="flex items-center justify-between p-6"><a href="#dashboard" className="flex items-center gap-3 text-xl font-bold text-white"><Layers3 aria-hidden />ProcureAI</a><Button variant="outline" className="text-slate-900 lg:hidden" aria-expanded={menu} aria-label="Abrir navegación" onClick={() => setMenu(!menu)}><Menu /></Button></div>
      <nav className={`${menu ? "block" : "hidden"} space-y-2 px-3 pb-5 lg:block`}>{navigation.map(([key, label, Icon]) => <a key={key} href={`#${key}`} aria-current={route === key ? "page" : undefined} className={`flex items-center gap-3 rounded-lg px-4 py-3 text-sm hover:bg-slate-800 focus-visible:ring-2 ${route === key ? "bg-blue-900 text-white" : ""}`}><Icon size={18} aria-hidden />{label}</a>)}</nav>
      <p className="hidden px-7 py-6 text-xs leading-6 text-slate-400 lg:block">Una sola organización<br />Revisión humana persistida<br />Acceso autenticado · {user.role}</p>
    </aside>
    <div className="lg:ml-64"><header className="flex flex-wrap items-center justify-between gap-3 border-b bg-white px-6 py-5"><p className="text-sm text-slate-500">Gestión de compras / {title}</p><span className="badge">{user.username} · {user.role}</span></header>
      <main id="main-content" className="mx-auto max-w-screen-2xl space-y-6 p-4 sm:p-8" tabIndex={-1}>
        <div><h1 className="text-2xl font-semibold tracking-tight">{title}</h1><p className="mt-2 text-sm text-slate-500">Decisiones respaldadas por datos, evidencia y versiones.</p></div>
        {error && <div role="alert" className="error">{error} <Button variant="outline" onClick={() => setRefresh(n => n + 1)}>Reintentar</Button></div>}
        {loading && <p role="status">Cargando datos persistidos…</p>}
        {route === "dashboard" && <><section aria-label="Indicadores reales" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[["requisitions", "Requisiciones"], ["documents", "Documentos cargados"], ["pending_review", "Pendientes de revisión"], ["processing", "En procesamiento"], ["approved", "Recomendaciones aprobadas"], ["failed", "Análisis con error"]].map(([key, label]) => <article className="panel" key={key}><p className="text-sm text-slate-500">{label}</p><p className="mt-3 text-3xl font-semibold">{metrics?.[key] ?? "—"}</p></article>)}</section><p className="text-xs text-slate-500">Conteos de la base local. Una aprobación no constituye orden de compra.</p>{list}</>}
        {route === "requisitions" && <><section className="panel"><h2 className="mb-4 text-lg font-semibold">Nueva requisición</h2><form onSubmit={createRequisition} className="grid gap-4 md:grid-cols-2"><label>Título<input name="title" required minLength={3} maxLength={200} /></label><label>Moneda de comparación<select name="comparison_currency"><option>USD</option></select></label><label className="md:col-span-2">Descripción<textarea name="description" required maxLength={10000} /></label><label>Potencia mínima<input name="minimum_power" required inputMode="decimal" pattern="[0-9]+(\.[0-9]+)?" /></label><label>Unidad<select name="unit"><option>kW</option><option>kVA</option></select></label><label>Régimen<select name="rating"><option>COP</option><option>PRP</option></select></label><Button disabled={saving} type="submit">{saving ? "Guardando…" : "Crear requisición"}</Button></form><p className="mt-3 text-xs text-slate-500">Requisito aportado manualmente. El motor actual compara en USD; no se aplican tasas ficticias a estas requisiciones.</p></section>
          <section className="panel space-y-4"><label>Buscar requisiciones<input value={query} onChange={e => { setQuery(e.target.value); setOffset(0); }} /></label>{requisitions?.items.length ? requisitions.items.map(r => <details className="rounded-lg border p-4" key={r.id}><summary className="cursor-pointer font-medium">{r.title} · {stateLabels[r.status]}</summary><p className="my-2 whitespace-pre-wrap text-sm">{r.description}</p><p className="break-all text-xs">{r.id} · {new Date(r.created_at).toLocaleString("es")}</p><p className="my-2">≥ {r.technical_requirement.minimum_power} {r.technical_requirement.unit} {r.technical_requirement.rating} · {r.comparison_currency}</p><Button onClick={() => { setSelected(r.id); location.hash = "documents"; }}>Cargar ofertas para esta requisición</Button></details>) : <p className="empty">No hay requisiciones.</p>}<Pagination offset={offset} total={requisitions?.total ?? 0} onChange={setOffset} /></section></>}
        {route === "documents" && (canProcure ? <><section className="panel"><label>Requisición para el análisis<select value={selected} onChange={e => setSelected(e.target.value)}><option value="">Escenario ficticio explícito generator_demo_v1</option>{requisitions?.items.map(r => <option key={r.id} value={r.id}>{r.title}</option>)}</select></label></section><DocumentAnalysis key={selected} requisitionId={selected} onReview={openReview} /></> : <p>Su rol dispone de acceso de lectura a las evaluaciones y sus evidencias.</p>)}
        {["evaluations", "history", "reports"].includes(route) && <><p className="text-sm text-slate-500">Abra una evaluación para consultar su comparación, historial y reportes versionados.</p>{list}</>}
        {reviewId && <ReviewWorkspace key={reviewId} id={reviewId} />}
        {route === "demo" && (canProcure ? <Demo /> : <p>Ejecutar fixtures requiere rol PROCUREMENT o ADMIN.</p>)}
        {route === "assistant" && <ProcurementAssistant />}
        {route === "quality" && (user.role === "ADMIN" ? <ProcurementAssistant key="quality" administrative /> : <p>Se requiere rol administrador.</p>)}
      </main>
    </div>
  </div>;
}

export function Pagination({ offset, total, onChange }: { offset: number; total: number; onChange: (value: number) => void }) {
  return <div className="flex flex-wrap items-center gap-3 text-sm"><Button variant="outline" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - 20))}>Anterior</Button><span>{total ? `${offset + 1}–${Math.min(offset + 20, total)} de ${total}` : "0 resultados"}</span><Button variant="outline" disabled={offset + 20 >= total} onClick={() => onChange(offset + 20)}>Siguiente</Button></div>;
}
