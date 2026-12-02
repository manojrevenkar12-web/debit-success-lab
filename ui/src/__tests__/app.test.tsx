import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { checkText, eur, signedEur } from "../lib/format";
import fixture from "./fixture.json";

afterEach(() => vi.restoreAllMocks());
const ok = (body: unknown = fixture) => new Response(JSON.stringify(body));

describe("dashboard", () => {
  it("shows a skeleton, then every section", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok());
    render(<App />);
    expect(screen.getAllByLabelText("Loading results").length).toBeGreaterThan(0);
    for (const h of [/timing problem/, /Every retry policy/, /still under-counts/, /approve, check or block/, /Who owns each model/, /What the team does next/]) {
      expect(await screen.findByRole("heading", { name: h })).toBeTruthy();
    }
    expect(screen.getByRole("img", { name: /retry model chose day 10 and it was paid/ })).toBeTruthy();
  });

  it("traces the example payer day by day", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok());
    render(<App />);
    const strip = await screen.findByRole("table", { name: /chance of success for each day/ });
    expect(within(strip).getAllByRole("cell")).toHaveLength(14);
    expect(within(strip).getByTitle(/Day \+3: .*a fixed retry day/)).toBeTruthy();
  });

  it("puts the retry model ahead of fixed retries and marks the amber guardrail", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok());
    render(<App />);
    expect(await screen.findByText("+€9,680")).toBeTruthy();
    expect(screen.getByText("Guardrail missed")).toBeTruthy();
    expect(screen.getAllByText("missed")).toHaveLength(1);
  });

  it("shows empty states when a run has no example payer or scorecard", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok({ ...fixture, example: null, scorecard: [] }));
    render(<App />);
    expect(await screen.findByText("No traced payer in this run")).toBeTruthy();
    expect(screen.getByText("No scorecard in this run")).toBeTruthy();
  });

  it("explains a failed load and retries", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("", { status: 500 })).mockResolvedValue(ok());
    render(<App />);
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
    fireEvent.click(screen.getByText("Try again"));
    expect(await screen.findByRole("heading", { name: /Every retry policy/ })).toBeTruthy();
    expect(spy).toHaveBeenCalledTimes(2);
  });

  it("formats the way people read it", () => {
    expect(eur(-13152.4)).toBe("−€13,152");
    expect(signedEur(9680)).toBe("+€9,680");
    expect(checkText({ name: "AUC", value: 0.8198, limit: 0.8, kind: "min", ok: true })).toBe("0.82 (at least 0.80)");
    expect(checkText({ name: "gap", value: 0.2533, limit: 0.25, kind: "max", ok: false })).toBe("0.253 (at most 0.250)");
    expect(checkText({ name: "c", value: 12.77, limit: 150, kind: "max", ok: true })).toBe("13 (at most 150)");
  });
});
