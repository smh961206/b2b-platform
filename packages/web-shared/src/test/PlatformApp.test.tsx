import { render, screen } from "@testing-library/react";

import { PlatformApp } from "../PlatformApp";

describe("PlatformApp", () => {
  it("renders an accessible loading state", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => undefined)),
    );
    render(<PlatformApp kind="admin" />);
    expect(screen.getByLabelText("系统加载中")).toBeTruthy();
  });
});

