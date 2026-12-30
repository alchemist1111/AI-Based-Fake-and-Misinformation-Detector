import { describe, expect, it } from "vitest";
import { actionsFor, canManage } from "./userActions";

const person = (role, id = role) => ({ id, role });

describe("canManage", () => {
  it("lets an admin manage ordinary users only", () => {
    const admin = person("admin");
    expect(canManage(admin, person("user"))).toBe(true);
    expect(canManage(admin, person("admin", "other"))).toBe(false);
    expect(canManage(admin, person("super_admin"))).toBe(false);
  });

  it("lets the super admin manage users and admins", () => {
    const boss = person("super_admin");
    expect(canManage(boss, person("user"))).toBe(true);
    expect(canManage(boss, person("admin"))).toBe(true);
  });

  it("never lets anyone change themselves or the super admin", () => {
    const boss = person("super_admin", "same");
    expect(canManage(boss, boss)).toBe(false);
    expect(canManage(person("admin", "same"), person("admin", "same"))).toBe(false);
    expect(canManage(person("admin"), person("super_admin"))).toBe(false);
  });
});

describe("actionsFor", () => {
  const labels = (target) => actionsFor(target).map((action) => `${action.label}:${action.status}`);

  it("offers suspend and delete for an active account", () => {
    expect(labels({ status: "active" })).toEqual(["Suspend:suspended", "Delete:deleted"]);
  });

  it("offers reactivate and delete for a suspended account", () => {
    expect(labels({ status: "suspended" })).toEqual(["Reactivate:active", "Delete:deleted"]);
  });

  it("offers only restore for a deleted account, and warns about an open invitation", () => {
    expect(labels({ status: "deleted" })).toEqual(["Restore:active"]);
    const [restore] = actionsFor({ status: "deleted", is_pending_invite: true });
    expect(restore.message).toMatch(/until the invitation is accepted/i);
  });
});