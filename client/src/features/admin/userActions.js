/** Which accounts the signed-in person may switch on or off. The server enforces the same rules. */
export function canManage(actor, target) {
  if (actor.id === target.id) return false;
  if (target.role === "super_admin") return false;
  if (actor.role !== "super_admin" && target.role !== "user") return false;
  return true;
}

/** The buttons for one account, depending on its state. */
export function actionsFor(target) {
  if (target.status === "active") {
    return [
      {
        key: "suspend",
        label: "Suspend",
        status: "suspended",
        confirmLabel: "Suspend account",
        variant: "danger",
        message:
          "They will be signed out right away and cannot sign in until you reactivate the account.",
        done: "has been suspended.",
      },
      deleteAction(),
    ];
  }
  if (target.status === "suspended") {
    return [
      {
        key: "reactivate",
        label: "Reactivate",
        status: "active",
        confirmLabel: "Reactivate account",
        variant: "primary",
        message: "They will be able to sign in again.",
        done: "has been reactivated.",
      },
      deleteAction(),
    ];
  }
  return [
    {
      key: "restore",
      label: "Restore",
      status: "active",
      confirmLabel: "Restore account",
      variant: "primary",
      message: target.is_pending_invite
        ? "The account comes back, but it stays switched off until the invitation is accepted."
        : "They will be able to sign in again.",
      done: "has been restored.",
    },
  ];
}

function deleteAction() {
  return {
    key: "delete",
    label: "Delete",
    status: "deleted",
    confirmLabel: "Delete account",
    variant: "danger",
    message:
      "They will be signed out right away and cannot sign in. You can restore the account later.",
    done: "has been deleted.",
  };
}