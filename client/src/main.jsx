import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Provider } from "react-redux";
import App from "./App";
import SessionGate from "./features/auth/SessionGate";
import { restoreSession } from "./features/auth/session";
import "./index.css";
import { store } from "./store";

store.dispatch(restoreSession());

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <Provider store={store}>
      <SessionGate>
        <App />
      </SessionGate>
    </Provider>
  </StrictMode>,
);