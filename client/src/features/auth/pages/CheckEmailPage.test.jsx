import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";

const user = userEvent.setup();
const entry = { pathname: "/check-email", state: { email: "jane@example.com" } };
const RESEND = `${API}/auth/resend-verification/`;
const SENT = "If this address has an unverified account, we have sent a new link.";

describe("CheckEmailPage", () => {
  it("names the address the email went to", () => {
    renderApp(entry);
    expect(screen.getByText("jane@example.com")).toBeInTheDocument();
    expect(screen.getByText(/24 hours/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Email address")).not.toBeInTheDocument();
  });

  it("sends the email again and then waits before allowing another", async () => {
    let body;
    server.use(
      http.post(RESEND, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: SENT }, { status: 202 });
      }),
    );
    renderApp(entry);
    await user.click(screen.getByRole("button", { name: "Send the email again" }));

    expect(await screen.findByRole("status")).toHaveTextContent(SENT);
    expect(body).toEqual({ email: "jane@example.com" });
    const button = screen.getByRole("button", { name: /you can send it again in 1 minute/i });
    expect(button).toBeDisabled();
  });

  it("tells the person when they have asked too often", async () => {
    server.use(
      http.post(RESEND, () =>
        HttpResponse.json(
          { detail: "Request was throttled. Expected available in 1800 seconds." },
          { status: 429 },
        ),
      ),
    );
    renderApp(entry);
    await user.click(screen.getByRole("button", { name: "Send the email again" }));
    expect(await screen.findByRole("status")).toHaveTextContent(/too many times.*30 minutes/i);
    expect(screen.getByRole("button", { name: /30 minutes/ })).toBeDisabled();
  });

  it("shows an error when the server cannot be reached", async () => {
    server.use(http.post(RESEND, () => HttpResponse.error()));
    renderApp(entry);
    await user.click(screen.getByRole("button", { name: "Send the email again" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    expect(screen.getByRole("button", { name: "Send the email again" })).toBeEnabled();
  });

  it("asks for the address when the page is opened without one", async () => {
    let body;
    server.use(
      http.post(RESEND, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: SENT }, { status: 202 });
      }),
    );
    renderApp("/check-email");
    await user.click(screen.getByRole("button", { name: "Send the email again" }));
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/valid email/i);

    await user.type(screen.getByLabelText("Email address"), "Jane@Example.com");
    await user.click(screen.getByRole("button", { name: "Send the email again" }));
    expect(await screen.findByRole("status")).toHaveTextContent(SENT);
    expect(body).toEqual({ email: "Jane@Example.com" }); // the server lowercases it
  });
});