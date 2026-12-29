import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderApp } from "../tests/utils";

describe("AppRoutes", () => {
  it.each([
    ["/register", "Create your account"],
    ["/terms", "Terms of use"],
    ["/privacy", "Privacy notice"],
    ["/nowhere", "Page not found"],
  ])("%s shows %s", (path, heading) => {
    renderApp(path);
    expect(screen.getByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
  });

  it("marks the legal pages as drafts", () => {
    renderApp("/terms");
    expect(screen.getByText(/draft for the project/i)).toBeInTheDocument();
  });
});