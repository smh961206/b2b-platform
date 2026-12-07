import { PlatformApp } from "@b2b/web-shared";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <PlatformApp kind="supplier" />
  </StrictMode>,
);

