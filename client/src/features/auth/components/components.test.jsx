import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import AuthLayout from "./AuthLayout";
import PasswordRules from "./PasswordRules";

describe("PasswordRules", () => {
  it("lists the three rules, all unmet at first", () => {
    render(<PasswordRules password="" />);
    const items = screen.getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(items[0]).toHaveTextContent("At least 8 characters (not met)");
    expect(items[1]).toHaveTextContent("Contains a letter (not met)");
    expect(items[2]).toHaveTextContent("Contains a number (not met)");
  });

  it("updates as the person types", async () => {
    function Demo() {
      const [value, setValue] = useState("");
      return (
        <>
          <input aria-label="pw" value={value} onChange={(event) => setValue(event.target.value)} />
          <PasswordRules password={value} />
        </>
      );
    }
    render(<Demo />);
    const items = () => screen.getAllByRole("listitem").map((item) => item.textContent);

    await userEvent.type(screen.getByLabelText("pw"), "abc");
    expect(items()).toEqual([
      "○At least 8 characters (not met)",
      "✓Contains a letter (met)",
      "○Contains a number (not met)",
    ]);

    await userEvent.type(screen.getByLabelText("pw"), "defg1");
    expect(items().every((text) => text.startsWith("✓"))).toBe(true);
  });
});

describe("AuthLayout", () => {
  it("shows the app name, a page title, the content and the footer", () => {
    render(
      <AuthLayout title="Sign in" subtitle="Welcome back" footer={<a href="/register">Create one</a>}>
        <p>Form goes here</p>
      </AuthLayout>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByText("Welcome back")).toBeInTheDocument();
    expect(screen.getByText("Fake News Detector")).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveTextContent("Form goes here");
    expect(screen.getByRole("link", { name: "Create one" })).toBeInTheDocument();
  });

  it("works without a subtitle or footer", () => {
    render(<AuthLayout title="Only a title">x</AuthLayout>);
    expect(screen.getByRole("heading", { name: "Only a title" })).toBeInTheDocument();
  });
});