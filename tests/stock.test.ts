import { describe, expect, it } from "vitest";
import { stockDaysLeft } from "@/lib/stock";

describe("stockDaysLeft", () => {
  it("redondea hacia abajo, igual en el panel y en el resumen de IA", () => {
    expect(stockDaysLeft(6, 2)).toBe(3);
    expect(stockDaysLeft(5, 1.2)).toBe(4);
    expect(stockDaysLeft(40, 95)).toBe(0); // menos de 1 día
  });
});
