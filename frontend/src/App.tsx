import { useState } from "react";
import { ArrowRight, CheckCircle2, FileText, Layers3, ShieldCheck } from "lucide-react";
import { Button } from "./components/ui/button";
import type { Snapshot } from "./types";
import { Evidence } from "./components/Evidence";
import { DocumentAnalysis } from "./components/DocumentAnalysis";

const labels = { eligible: "Cumple", clarification_required: "Requiere aclaración", ineligible: "No cumple" };

// Formato de cadenas decimales: la UI no convierte ni recalcula dinero con Number.
function money(value: string | null) {
  if (value === null) return "No comparable";
  const [whole, cents = "00"] = value.split(".");
  return `USD ${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ".")},${cents.padEnd(2, "0")}`;
}

export default function App() {
  const [data, setData] = useState<Snapshot | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function runDemo() {
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/v1/demo/evaluations", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mode: "fixtures" }),
      });
      if (!response.ok) throw new Error(`No se pudo ejecutar la evaluación (HTTP ${response.status}). Comprueba la API y las migraciones.`);
      setData(await response.json() as Snapshot);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Error de conexión con el servidor.");
    } finally { setBusy(false); }
  }

  return <div className="min-h-screen bg-slate-50 text-slate-900">
    <header className="border-b bg-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-5">
        <a href="/" className="flex items-center gap-3 text-xl font-semibold tracking-tight"><span className="rounded-xl bg-teal-800 p-2 text-white"><Layers3 aria-hidden size={23} /></span>ProcureAI</a>
        <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-900">Entorno local · Revisión humana</span>
      </div>
    </header>
    <main className="mx-auto max-w-6xl space-y-7 px-6 py-10">
      <section className="flex flex-wrap items-end justify-between gap-5">
        <div><p className="mb-2 text-xs font-semibold uppercase tracking-widest text-teal-800">Procura / Evaluación técnica</p>
          <h1 className="text-3xl font-semibold tracking-tight">Cada oferta, con evidencia.</h1>
          <p className="mt-3 max-w-2xl text-slate-600">Compara propuestas con reglas explícitas, datos trazables y revisión humana.</p></div>
        <div className="space-y-2"><p className="text-xs text-slate-500">Demostración · Fixtures · Sin IA</p><Button onClick={runDemo} disabled={busy}><ArrowRight aria-hidden size={17} />{busy ? "Evaluando…" : "Ejecutar demo con fixtures"}</Button></div>
      </section>

      <DocumentAnalysis />

      <section className="grid gap-4 md:grid-cols-3" aria-label="Contexto de evaluación">
        {[
          ["Requisito técnico", "≥ 1.200 kW COP", "Sin equivalencias implícitas con kVA o PRP"],
          ["Cambio ficticio", "1 EUR = 1,10 USD", "Normalización determinística con Decimal"],
          ["Control de decisión", "Revisión humana", "La recomendación no adjudica ni envía mensajes"],
        ].map(([title, value, subtitle]) => <div className="rounded-xl border bg-white p-5" key={title}><p className="text-sm text-slate-500">{title}</p><p className="mt-2 text-xl font-semibold">{value}</p><p className="mt-2 text-xs leading-relaxed text-slate-500">{subtitle}</p></div>)}
      </section>

      {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-red-800">{error}</div>}

      {!data ? <section className="rounded-xl border border-dashed bg-white px-6 py-16 text-center">
        <FileText aria-hidden className="mx-auto mb-4 text-slate-400" size={36} />
        <h2 className="text-lg font-semibold">Un caso reproducible, cuatro documentos</h2>
        <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-slate-500">A, B, C y la copia A2. Ejecuta la demo para evaluar los fixtures TXT incluidos, detectar duplicados y consultar las citas. Esta opción usa valores precargados, sin cargar PDF ni usar un LLM; el análisis documental M3 es independiente.</p>
      </section> : <>
        <section className="rounded-xl border border-teal-200 bg-teal-50 p-5" aria-label="Resultado">
          <div className="flex gap-3"><CheckCircle2 aria-hidden className="shrink-0 text-teal-800" /><div>
            <h2 className="font-semibold">Recomendación para revisión: {data.evaluation.recommended_offer_id ?? "Sin ofertas comparables"}</h2>
            <p className="mt-1 text-sm text-teal-900">Orden por precio USD y luego plazo: {data.evaluation.ranking.join(" → ") || "Sin ranking"}. Solo ofertas técnicamente elegibles, comparables y no duplicadas.</p>
          </div></div>
        </section>
        <section className="overflow-hidden rounded-xl border bg-white" aria-labelledby="comparison-title">
          <div className="border-b px-5 py-4"><h2 id="comparison-title" className="font-semibold">Comparación de ofertas</h2><p className="mt-1 text-xs text-slate-500">Importes normalizados; los datos ausentes se muestran explícitamente.</p></div>
          <div className="overflow-x-auto"><table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500"><tr>{["Oferta", "Potencia", "Estado técnico", "Precio USD", "Entrega", "Garantía", "Comparación"].map(h => <th key={h} scope="col" className="whitespace-nowrap px-5 py-3 font-medium">{h}</th>)}</tr></thead>
            <tbody>{data.evaluation.results.map(result => {
              const offer = data.offers.find(o => o.id === result.offer_id)!;
              return <tr key={offer.id} className="border-t" data-testid={`offer-${offer.id}`}>
                <th scope="row" className="px-5 py-5">{offer.id}</th>
                <td className="whitespace-nowrap px-5 py-5">{offer.power?.value ?? "—"} {offer.unit?.value} {offer.rating?.value}</td>
                <td className="px-5 py-5"><span className={`inline-block whitespace-nowrap rounded-full px-2 py-1 text-xs ${result.technical_status === "eligible" ? "bg-teal-50 text-teal-900" : "bg-amber-50 text-amber-900"}`}>{labels[result.technical_status]}</span></td>
                <td className="whitespace-nowrap px-5 py-5 font-medium">{money(result.normalized_price_usd)}</td>
                <td className="whitespace-nowrap px-5 py-5">{offer.delivery_days ? `${offer.delivery_days.value} días` : "No indicada"}</td>
                <td className="whitespace-nowrap px-5 py-5">{offer.warranty_months ? `${offer.warranty_months.value} meses` : <span className="text-amber-800">No indicada</span>}</td>
                <td className="px-5 py-5">{result.duplicate_of ? `Duplicado de ${result.duplicate_of}` : result.comparable ? "Incluida" : "Excluida"}</td>
              </tr>;
            })}</tbody>
          </table></div>
        </section>
        <section className="grid gap-4 md:grid-cols-2" aria-label="Hallazgos y fuentes">
          {data.evaluation.results.map(result => <article key={result.offer_id} className="rounded-xl border bg-white p-5">
            <h3 className="font-semibold">Oferta {result.offer_id} · Motivos y trazabilidad</h3>
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">{result.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
            <Evidence offer={data.offers.find(o => o.id === result.offer_id)!} />
          </article>)}
        </section>
        <section className="rounded-xl border bg-white p-5 text-xs leading-relaxed text-slate-500" aria-label="Registro de ejecución">
          <p className="break-all">Evaluación persistida: {data.id} · {new Date(data.created_at).toLocaleString("es")}</p>
          <p>Reglas {data.evaluation.rules_version} · Modo {data.mode} · IA: {data.ai_usage.calls} llamadas, {data.ai_usage.tokens} tokens, USD {data.ai_usage.cost_usd}</p>
          <p>Fuente del requisito: {data.requirement.source.document_id}, pág. {data.requirement.source.page}: «{data.requirement.source.quote}»</p>
          {data.exchange_rates.map(rate => <p key={rate.currency}>Fuente del cambio: {rate.source.document_id}, pág. {rate.source.page}: «{rate.source.quote}»</p>)}
        </section>
      </>}
      <footer className="flex items-center gap-2 border-t pt-5 text-xs text-slate-500"><ShieldCheck aria-hidden size={16} />Datos ficticios. Ninguna adjudicación ni comunicación automática.</footer>
    </main>
  </div>;
}
