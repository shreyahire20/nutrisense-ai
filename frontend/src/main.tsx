import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
// Design system, in cascade order: tokens, element defaults, layout helpers, components.
import "./design/tokens.css";
import "./design/base.css";
import "./design/layout.css";
import "./design/components.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
