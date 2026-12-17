import type { Offer } from "../types";

const fieldLabels: Record<string, string> = {
  power: "Potencia", unit: "Unidad", rating: "Régimen", price: "Precio",
  currency: "Moneda", delivery_days: "Entrega", warranty_months: "Garantía",
};

export function Evidence({ offer, uploaded = false }: { offer: Offer; uploaded?: boolean }) {
  return <details className="mt-3 text-sm">
    <summary className="cursor-pointer font-medium text-teal-800">Ver evidencia original</summary>
    <p className="my-2 break-all text-xs text-slate-500">SHA-256: {offer.document_sha256}</p>
    {uploaded && <a download className="mb-3 inline-block text-teal-800 underline" href={`/api/v1/documents/${offer.document_id}/original`}>Descargar documento original</a>}
    <ul className="space-y-2 border-l-2 border-teal-200 pl-3">
      {[offer.power, offer.unit, offer.rating, offer.price, offer.currency, offer.delivery_days, offer.warranty_months]
        .map((field, index) => {
          if (!field) return null;
          const key = ["power", "unit", "rating", "price", "currency", "delivery_days", "warranty_months"][index];
          const source = field.source;
          if (!source) return <li key={key}>{fieldLabels[key]}: {field.value} · Aportado manualmente, sin evidencia documental</li>;
          return <li key={key}><span className="text-xs text-slate-500">{fieldLabels[key]} · {source.document_id} · pág. {source.page}</span>
            <blockquote>«{source.quote}»</blockquote>
            {source.location && <p className="text-xs text-slate-500">Caracteres {source.location.char_start}–{source.location.char_end}
              {source.location.bounding_boxes.length > 0 ? ` · Cajas PDF: ${source.location.bounding_boxes.map(box => box.map(v => v.toFixed(1)).join(", ")).join(" / ")}` : " · Sin coordenadas geométricas"}</p>}
          </li>;
        })}
    </ul>
  </details>;
}
