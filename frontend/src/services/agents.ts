import { ref } from "vue";
import { getAgents, type Agent, BACKEND_BASE_URL } from "./backend";

export type { Agent };

export const agents = ref<Agent[]>([]);
let loadPromise: Promise<Agent[]> | undefined;

function toFullPortraitUrl(url: string): string {
  if (url.startsWith("http://") || url.startsWith("https://")) {
    return url;
  }
  return `${BACKEND_BASE_URL}${url.startsWith("/") ? "" : "/"}${url}`;
}

export async function loadAgents(reload = false): Promise<Agent[]> {
  if (agents.value.length > 0 && !reload) {
    return agents.value;
  }
  if (!reload && loadPromise) {
    return loadPromise;
  }

  loadPromise = (async () => {
    try {
      const loaded = await getAgents();
      agents.value = loaded;
      return loaded;
    } finally {
      loadPromise = undefined;
    }
  })();

  return loadPromise;
}

export function getCachedAgents(): Agent[] {
  return agents.value;
}

export function findAgentById(id: number | null | undefined): Agent | undefined {
  if (id === null || id === undefined) {
    return undefined;
  }
  return agents.value.find((agent) => agent.id === id);
}

export function findAgentByKey(key: string | null | undefined): Agent | undefined {
  if (!key) {
    return undefined;
  }
  const normalizedKey = key.toLowerCase();
  return agents.value.find((agent) => agent.key.toLowerCase() === normalizedKey);
}

export function resolveAgentPortraitUrl(
  agentId?: number | null,
  fallbackKey: string = "default",
): string {
  if (agentId !== null && agentId !== undefined) {
    const agent = findAgentById(agentId);
    if (agent?.portrait_url) {
      return toFullPortraitUrl(agent.portrait_url);
    }
  }

  const fallbackAgent = findAgentByKey(fallbackKey);
  if (fallbackAgent?.portrait_url) {
    return toFullPortraitUrl(fallbackAgent.portrait_url);
  }

  return `${BACKEND_BASE_URL}/api/v1/assets/portraits/agents/${fallbackKey || "default"}`;
}

export function resolveAgentName(
  agentId?: number | null,
  fallbackName?: string,
): string | undefined {
  if (agentId !== null && agentId !== undefined) {
    const agent = findAgentById(agentId);
    if (agent?.name) {
      return agent.name;
    }
  }
  return fallbackName;
}

export function clearAgentsCache(): void {
  agents.value = [];
  loadPromise = undefined;
}

export function setCachedAgentsForTest(newAgents: Agent[]): void {
  agents.value = newAgents;
  loadPromise = undefined;
}
