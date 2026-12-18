import { api, type Page } from "./api";
import type { Analysis } from "../types";

export type Requisition = { id: string; title: string; description: string; status: string; created_at: string; technical_requirement: { minimum_power: string; unit: string; rating: string }; comparison_currency: string };
export type RunSummary = Pick<Analysis, "id" | "requisition_id" | "status" | "review_state" | "provider"> & { created_at: string };
export async function allPages<T>(path: string): Promise<T[]> {
  const items: T[] = [];
  for (let offset = 0; ; offset += 100) {
    const page = await api<Page<T>>(`${path}${path.includes("?") ? "&" : "?"}limit=100&offset=${offset}`);
    items.push(...page.items);
    if (items.length >= page.total || !page.items.length) return items;
  }
}
export const stages = ["Requisitos", "Cotizaciones", "Análisis", "Comparación", "Revisión humana", "Decisión y reportes"];
export const roleLabels: Record<string, string> = { ADMIN: "Administración", PROCUREMENT: "Compras", REVIEWER: "Evaluador", AUDITOR: "Auditoría" };
