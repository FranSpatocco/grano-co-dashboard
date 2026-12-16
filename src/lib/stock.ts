// Días de stock restantes. Una sola regla para el panel y para el resumen de IA:
// se redondea siempre hacia abajo (no se promete un día que el stock no cubre) y
// 0 significa "menos de 1 día".

export function stockDaysLeft(onHand: number, dailyUse: number): number {
  return Math.max(0, Math.floor(onHand / dailyUse));
}
