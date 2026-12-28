import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import Alert from "./Alert";
import Button from "./Button";
import Checkbox from "./Checkbox";
import PasswordField from "./PasswordField";
import TextField from "./TextField";
import TextLink from "./TextLink";

describe("Button", () => {
  it("calls onClick", async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Save</Button>);
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("is a plain button unless it is asked to submit", () => {
    const { rerender } = render(<Button>Go</Button>);
    expect(screen.getByRole("button")).toHaveAttribute("type", "button");
    rerender(<Button type="submit">Go</Button>);
    expect(screen.getByRole("button")).toHaveAttribute("type", "submit");
  });

  it("cannot be clicked while loading, so a form is not sent twice", async () => {
    const onClick = vi.fn();
    render(
      <Button loading onClick={onClick}>
        Sign in
      </Button>,
    );
    const button = screen.getByRole("button", { name: "Sign in" });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    await userEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("can be disabled", () => {
    render(<Button disabled>Nope</Button>);
    expect(screen.getByRole("button")).toBeDisabled();
  });
});

describe("TextField", () => {
  it("connects the label to the input", async () => {
    render(<TextField label="Email address" />);
    await userEvent.type(screen.getByLabelText("Email address"), "jane@example.com");
    expect(screen.getByLabelText("Email address")).toHaveValue("jane@example.com");
  });

  it("shows an error and links it to the input", () => {
    render(<TextField label="Email" error="Enter a valid email." hint="We never share it." />);
    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("We never share it. Enter a valid email.");
    expect(screen.getByText("Enter a valid email.")).toBeInTheDocument();
  });

  it("is not marked invalid without an error", () => {
    render(<TextField label="Name" />);
    expect(screen.getByLabelText("Name")).not.toHaveAttribute("aria-invalid");
  });

  it("passes other attributes through", () => {
    render(<TextField label="Name" name="full_name" autoComplete="name" required />);
    const input = screen.getByLabelText("Name");
    expect(input).toHaveAttribute("name", "full_name");
    expect(input).toHaveAttribute("autocomplete", "name");
    expect(input).toBeRequired();
  });
});

describe("PasswordField", () => {
  it("hides the password until the person asks to see it", async () => {
    render(<PasswordField label="Password" />);
    const input = screen.getByLabelText("Password");
    expect(input).toHaveAttribute("type", "password");

    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(input).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: "Hide password" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await userEvent.click(screen.getByRole("button", { name: "Hide password" }));
    expect(input).toHaveAttribute("type", "password");
  });

  it("does not submit the form when the eye button is used", async () => {
    const onSubmit = vi.fn((event) => event.preventDefault());
    render(
      <form onSubmit={onSubmit}>
        <PasswordField label="Password" />
      </form>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("asks the browser to offer the right saved password", () => {
    const { rerender } = render(<PasswordField label="Password" />);
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "current-password");
    rerender(<PasswordField label="Password" autoComplete="new-password" />);
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "new-password");
  });
});

describe("Checkbox", () => {
  it("toggles and has a label that can hold a link", async () => {
    render(
      <Checkbox
        label={
          <>
            I accept the <a href="/terms">terms</a>
          </>
        }
      />,
    );
    const box = screen.getByRole("checkbox", { name: /i accept the terms/i });
    expect(box).not.toBeChecked();
    await userEvent.click(box);
    expect(box).toBeChecked();
    expect(screen.getByRole("link", { name: "terms" })).toHaveAttribute("href", "/terms");
  });

  it("shows an error", () => {
    render(<Checkbox label="Accept" error="You must accept." />);
    expect(screen.getByRole("checkbox")).toHaveAccessibleDescription("You must accept.");
    expect(screen.getByRole("checkbox")).toHaveAttribute("aria-invalid", "true");
  });
});

describe("Alert", () => {
  it("announces errors at once", () => {
    render(<Alert variant="error">Wrong password</Alert>);
    expect(screen.getByRole("alert")).toHaveTextContent("Wrong password");
  });

  it("announces other messages politely", () => {
    render(
      <Alert variant="success" title="Done">
        Saved.
      </Alert>,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Done");
    expect(screen.getByRole("status")).toHaveTextContent("Saved.");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});

describe("TextLink", () => {
  it("links to a page of the app", () => {
    render(
      <MemoryRouter>
        <TextLink to="/login">Sign in</TextLink>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login");
  });
});