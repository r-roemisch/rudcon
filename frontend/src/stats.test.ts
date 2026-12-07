import { describe, expect, it } from "vitest";

import { type ConnectionState, connectionLine, type Numbers, numbersSummary } from "./stats";

const connection: ConnectionState = {
  kind: "x",
  on: false,
  account: "",
  connected_at: null,
  last_refresh_at: null,
  last_success_at: null,
  last_error: "",
  demo: false,
  credentials: true,
};

describe("connectionLine", () => {
  it("says how a Connection stands in a few words", () => {
    expect(connectionLine("website", { ...connection, kind: "none" })).toBe("No Connection yet, so no numbers.");
    expect(connectionLine("x", { ...connection, demo: true })).toBe("Demo mode: sample numbers, nothing is read");
    expect(connectionLine("x", connection)).toBe("Off");
    expect(connectionLine("x", { ...connection, credentials: false })).toBe("Off; the credentials are not in .env yet");
    expect(connectionLine("x", { ...connection, on: true, account: "@me", last_error: "Timed out." })).toBe(
      "Connected as @me; the last refresh failed",
    );
    expect(connectionLine("youtube", { ...connection, kind: "youtube", set_up: false })).toBe("Not set up");
  });
});

describe("numbersSummary", () => {
  it("gives the audience and the reach of 28 days", () => {
    const numbers = { audience: 1240, reach: 8013 } as Numbers;
    expect(numbersSummary("youtube", numbers)).toBe("1,240 subscribers, 8,013 views in 28 days");
    expect(numbersSummary("x", { ...numbers, audience: null, reach: null })).toBe("Subscribers hidden");
    expect(numbersSummary("x", null)).toBe("No numbers yet");
  });
});
