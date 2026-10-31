import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { getAgentsMock } = vi.hoisted(() => ({
  getAgentsMock: vi.fn(),
}));

vi.mock("../../frontend/src/services/backend", () => ({
  BACKEND_BASE_URL: "http://192.168.178.60:8095",
  getAgents: getAgentsMock,
}));

import {
  agents,
  clearAgentsCache,
  findAgentById,
  findAgentByKey,
  getCachedAgents,
  loadAgents,
  resolveAgentName,
  resolveAgentPortraitUrl,
  setCachedAgentsForTest,
} from "../../frontend/src/services/agents";

describe("agents service / store", () => {
  const sampleAgents = [
    {
      id: 1,
      key: "default",
      name: "Frieda",
      icon: "🤖",
      portrait_url: "/api/v1/assets/portraits/agents/default",
    },
    {
      id: 2,
      key: "hedwig",
      name: "Hedwig",
      icon: "🦉",
      portrait_url: "/api/v1/assets/portraits/agents/hedwig",
    },
    {
      id: 3,
      key: "external",
      name: "External Agent",
      icon: "🌐",
      portrait_url: "https://example.com/portrait.png",
    },
  ];

  beforeEach(() => {
    getAgentsMock.mockReset();
    clearAgentsCache();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("loads and caches agents from backend", async () => {
    getAgentsMock.mockResolvedValueOnce(sampleAgents);

    const result = await loadAgents();
    expect(result).toEqual(sampleAgents);
    expect(agents.value).toEqual(sampleAgents);
    expect(getCachedAgents()).toEqual(sampleAgents);
    expect(getAgentsMock).toHaveBeenCalledTimes(1);

    // Calling again returns cached without calling backend
    const secondCall = await loadAgents();
    expect(secondCall).toEqual(sampleAgents);
    expect(getAgentsMock).toHaveBeenCalledTimes(1);
  });

  it("forces reload when reload parameter is true", async () => {
    getAgentsMock
      .mockResolvedValueOnce(sampleAgents)
      .mockResolvedValueOnce([sampleAgents[0]]);

    await loadAgents();
    expect(getAgentsMock).toHaveBeenCalledTimes(1);

    const reloaded = await loadAgents(true);
    expect(reloaded).toEqual([sampleAgents[0]]);
    expect(getAgentsMock).toHaveBeenCalledTimes(2);
  });

  it("finds agents by ID", () => {
    setCachedAgentsForTest(sampleAgents);

    expect(findAgentById(1)).toEqual(sampleAgents[0]);
    expect(findAgentById(2)).toEqual(sampleAgents[1]);
    expect(findAgentById(99)).toBeUndefined();
    expect(findAgentById(null)).toBeUndefined();
    expect(findAgentById(undefined)).toBeUndefined();
  });

  it("finds agents by key case-insensitively", () => {
    setCachedAgentsForTest(sampleAgents);

    expect(findAgentByKey("default")).toEqual(sampleAgents[0]);
    expect(findAgentByKey("HEDWIG")).toEqual(sampleAgents[1]);
    expect(findAgentByKey("unknown")).toBeUndefined();
    expect(findAgentByKey("")).toBeUndefined();
    expect(findAgentByKey(null)).toBeUndefined();
  });

  it("resolves agent portrait URL by agent ID", () => {
    setCachedAgentsForTest(sampleAgents);

    expect(resolveAgentPortraitUrl(1)).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/default",
    );
    expect(resolveAgentPortraitUrl(2)).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/hedwig",
    );
    // Preserves external URL
    expect(resolveAgentPortraitUrl(3)).toBe(
      "https://example.com/portrait.png",
    );
  });

  it("falls back to fallbackKey when agent ID is missing or not found", () => {
    setCachedAgentsForTest(sampleAgents);

    // ID not found, matches Hedwig by key
    expect(resolveAgentPortraitUrl(99, "hedwig")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/hedwig",
    );
    // null ID, matches Hedwig by key
    expect(resolveAgentPortraitUrl(null, "hedwig")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/hedwig",
    );
    // Unknown fallbackKey constructs default endpoint
    expect(resolveAgentPortraitUrl(undefined, "custom")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/custom",
    );
    // No fallbackKey defaults to 'default'
    expect(resolveAgentPortraitUrl(undefined)).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/default",
    );
  });

  it("resolves agent name by agent ID with fallback", () => {
    setCachedAgentsForTest(sampleAgents);

    expect(resolveAgentName(1, "Fallback")).toBe("Frieda");
    expect(resolveAgentName(2, "Fallback")).toBe("Hedwig");
    expect(resolveAgentName(99, "Fallback")).toBe("Fallback");
    expect(resolveAgentName(null, "Fallback")).toBe("Fallback");
    expect(resolveAgentName(undefined, "Fallback")).toBe("Fallback");
  });
});
