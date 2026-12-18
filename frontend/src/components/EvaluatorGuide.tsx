import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useUser } from "./Auth";
import { Button } from "./ui/button";

type DemoCase = { enabled: boolean; analysis_id?: string; requisition_id?: string; status?: string };

export function EvaluatorGuide() {
  const user = useUser();
  const [demo, setDemo] = useState<DemoCase | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { api<DemoCase>("/demo/case").then(setDemo).catch(e => setError(e.message)); }, []);
  if (!demo?.enabled) return error ? <p role="alert">No se pudo consultar el caso de demostración: {error}</p> : null;
  const canStart = ["ADMIN", "PROCUREMENT"].includes(user.role);
  async function start() {
    setBusy(true); setError("");
    try {
      await api(`/analyses/${demo!.analysis_id}/execute`, {});
      location.hash = `process/${demo!.requisition_id}/2`;
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  return <section className="panel space-y-4 border-blue-300 bg-blue-50" aria-label="Guía del evaluador">
    <div><span className="badge">DEMO FICTICIA · Sin llamadas IA</span>
      <h2 className="mt-3 text-xl font-semibold">Ejercicio técnico · Orinoco Energy Solutions</h2>
      <p className="mt-2">Generador industrial de al menos 1.200 kW COP · Ofertas A, B, C y A2 · 1 EUR = 1,10 USD.</p></div>
    <details><summary className="cursor-pointer text-sm font-semibold">Qué comprobar en el caso Orinoco</summary><ol className="mt-3 list-decimal space-y-2 pl-6 text-sm">
      <li>Con <strong>demo.procurement</strong>, inicie el análisis precargado. Se leen los cuatro PDF originales mediante extracción <strong>simulada, sin LLM</strong>.</li>
      <li>Compare: A y C elegibles; B requiere aclarar kVA/PRP; A2 duplicado de A; C = USD 187.000; garantías ausentes en B y C.</li>
      <li>Revise la recomendación A por precio y plazo, sus citas y los borradores de B y C. Descargue PDF y Excel.</li>
      <li>Con <strong>demo.reviewer</strong>, registre «Revisado» con motivo y luego la decisión humana. No se adjudica ni se envían mensajes.</li>
      <li>Abra el asistente dentro del proceso: ya conoce la compra y el análisis. Con <strong>demo.auditor</strong>, consulte historial y versiones.</li>
    </ol></details>
    <div className="flex flex-wrap gap-3">
      <Button asChild><a href={`#process/${demo.requisition_id}`}>Recorrer el caso Orinoco paso a paso</a></Button>
      {canStart && demo.status === "queued" && <Button disabled={busy} onClick={start}>{busy ? "Encolando…" : "Iniciar análisis de demostración"}</Button>}
      <Button variant="outline" asChild><a href={`#process/${demo.requisition_id}/0`}>Ver requisición precargada</a></Button>
    </div>
    <p className="text-xs text-slate-600">Las cuentas de acceso se encuentran en la carpeta local de esta demostración. OpenAI está deshabilitado en esta demo. Reiniciar conserva el trabajo.</p>
    <p className="text-sm">Su responsabilidad: {user.role === "REVIEWER" ? "verificar las citas de A y C, comprobar la ambigüedad de B y el duplicado A2; registrar la revisión antes de decidir." : user.role === "AUDITOR" ? "consultar originales, decisiones justificadas y reportes versionados, sin modificar el caso." : "preparar las cotizaciones y ejecutar el análisis; después debe intervenir el evaluador."}</p>
    <details><summary className="cursor-pointer text-xs">Identificación técnica del caso</summary><p className="break-all font-mono text-xs">Análisis: {demo.analysis_id}</p></details>
    {error && <p role="alert" className="error">{error}</p>}
  </section>;
}
