// How long a signed-in person can be inactive before they are signed out on a device.
export const IDLE_MINUTES = { user: 30, admin: 15, super_admin: 15 };
export const DEFAULT_IDLE_MINUTES = 30;

export function idleMinutesFor(role) {
  return IDLE_MINUTES[role] ?? DEFAULT_IDLE_MINUTES;
}