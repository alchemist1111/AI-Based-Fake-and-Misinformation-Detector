import { setupServer } from "msw/node";

// The fake API used by tests. Each test adds the handlers it needs with server.use(...)
export const server = setupServer();